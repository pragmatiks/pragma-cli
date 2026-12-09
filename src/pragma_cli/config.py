"""CLI configuration management for contexts and credentials."""

from __future__ import annotations

import fcntl
import os
import stat
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx
import yaml
from pydantic import BaseModel, ValidationError


class MalformedConfigError(RuntimeError):
    """Raised when the config file exists but cannot be parsed or validated."""


class UnknownContextError(ValueError):
    """Raised when a context name is not in the configuration."""

    def __init__(self, context_name: str, available_context_names: Iterable[str]) -> None:
        """Name the unknown context and the contexts that exist.

        Args:
            context_name: Context name the caller asked for.
            available_context_names: Names of the contexts in the configuration.
        """
        super().__init__(
            f"Context '{context_name}' not found. Available contexts: {', '.join(available_context_names)}"
        )


@dataclass(frozen=True)
class ConfigPaths:
    """Where the CLI keeps its configuration, its lock and its credentials.

    Attributes:
        directory: The configuration directory.
        config_file: The config file holding the contexts.
        lock_file: The lock file serializing access to the config file.
        credentials_file: The file holding each context's session token.
    """

    directory: Path
    config_file: Path
    lock_file: Path
    credentials_file: Path


def compute_config_paths(xdg_config_home: str | None, resolve_home: Callable[[], Path]) -> ConfigPaths:
    """Compute the configuration paths following the XDG Base Directory specification.

    The directory rule matches the SDK's, which reads the credentials file
    the CLI writes.

    Args:
        xdg_config_home: The ``XDG_CONFIG_HOME`` value; unset or empty
            means ``~/.config``.
        resolve_home: Returns the user's home directory; called only when
            ``xdg_config_home`` is unset or empty.

    Returns:
        The paths under ``<XDG_CONFIG_HOME>/pragma``, else under
        ``~/.config/pragma``.
    """
    config_home = Path(xdg_config_home) if xdg_config_home else resolve_home() / ".config"
    directory = config_home / "pragma"

    return ConfigPaths(
        directory=directory,
        config_file=directory / "config",
        lock_file=directory / "config.lock",
        credentials_file=directory / "credentials",
    )


def resolve_config_paths() -> ConfigPaths:
    """Resolve the configuration paths from the environment at call time.

    Returns:
        The paths for the current ``XDG_CONFIG_HOME``, else for the home
        directory, which is looked up only then.
    """
    return compute_config_paths(os.getenv("XDG_CONFIG_HOME"), Path.home)


class ContextConfig(BaseModel):
    """Configuration for a single CLI context."""

    api_url: str
    auth_url: str | None = None
    project: str | None = None

    def derive_auth_url(self) -> str:
        """Get the auth URL, deriving from api_url if not explicitly set.

        Returns:
            Auth URL for Clerk authentication.
        """
        if self.auth_url:
            return self.auth_url

        parsed = urlparse(self.api_url)
        if parsed.hostname in ("localhost", "127.0.0.1"):
            return "http://localhost:3000"

        return self.api_url.replace("://api.", "://app.")


class PragmaConfig(BaseModel):
    """CLI configuration with multiple named contexts."""

    current_context: str
    contexts: dict[str, ContextConfig]


def default_config() -> PragmaConfig:
    """Return the built-in default config used when no file exists.

    Returns:
        PragmaConfig with a single ``default`` context pointing at prod.
    """
    return PragmaConfig(
        current_context="default",
        contexts={"default": ContextConfig(api_url="https://api.pragmatiks.io")},
    )


def parse_config_text(text: str, config_file: Path) -> PragmaConfig:
    """Parse raw YAML into a validated PragmaConfig.

    Args:
        text: Raw config file contents.
        config_file: Path the text was read from, named in the error.

    Returns:
        Validated PragmaConfig; the default config when the text is empty
        or only whitespace.

    Raises:
        MalformedConfigError: If the text is invalid YAML or fails Pydantic validation.
    """
    if not text.strip():
        return default_config()

    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise MalformedConfigError(f"config file at {config_file} is malformed: {error}") from error

    try:
        return PragmaConfig.model_validate(data)
    except ValidationError as error:
        raise MalformedConfigError(f"config file at {config_file} is malformed: {error}") from error


def validate_lock_descriptor(descriptor: int, lock_file: Path) -> None:
    """Validate that ``descriptor`` refers to a regular file and close it on failure.

    Args:
        descriptor: Already-opened lock file descriptor.
        lock_file: Path ``descriptor`` was opened from, named in the error.

    Raises:
        RuntimeError: If the descriptor does not refer to a regular file.
            The descriptor is closed before raising.
        OSError: If ``os.fstat`` fails. The descriptor is closed before
            propagating.
    """
    try:
        file_status = os.fstat(descriptor)
    except OSError:
        os.close(descriptor)
        raise

    if not stat.S_ISREG(file_status.st_mode):
        os.close(descriptor)
        raise RuntimeError(
            f"Refusing to use {lock_file}: not a regular file. "
            "This may indicate tampering or a misconfigured config directory."
        )


def open_lock_file_for_write(lock_file: Path) -> int:
    """Open the config lock file for writing, creating it if missing.

    Uses ``O_NOFOLLOW`` so an attacker cannot point ``config.lock`` at
    another file to break mutual exclusion. Verifies that the opened
    descriptor refers to a regular file — ``ELOOP`` from the open itself
    blocks symlink attacks, and the ``fstat`` check defends against
    directories, pipes, and device nodes pre-planted at the lock path.

    Args:
        lock_file: Path of the config lock file.

    Returns:
        File descriptor opened ``O_RDWR | O_CREAT | O_NOFOLLOW``.

    Raises:
        RuntimeError: If the lock path is not a regular file.
        OSError: If the lock file cannot be created or opened.
    """  # noqa: DOC502
    descriptor = os.open(
        lock_file,
        os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,
        0o600,
    )
    validate_lock_descriptor(descriptor, lock_file)
    return descriptor


def open_lock_file_for_read(lock_file: Path) -> int:
    """Open an existing config lock file for a shared read lock.

    Deliberately omits ``O_CREAT`` so the read path never writes to
    disk. On read-only homes (CI sandboxes, restricted NFS) this lets
    every CLI command that only reads config complete successfully,
    even when ``config.lock`` has never been created. Callers fall
    back to lock-free reads on ``FileNotFoundError`` because the
    absence of the lock file implies no concurrent writer exists.

    Args:
        lock_file: Path of the config lock file.

    Returns:
        File descriptor opened ``O_RDONLY | O_NOFOLLOW``.

    Raises:
        RuntimeError: If the lock path is not a regular file.
        FileNotFoundError: If ``config.lock`` does not yet exist.
        OSError: If the lock file cannot be opened for any other reason.
    """  # noqa: DOC502
    descriptor = os.open(
        lock_file,
        os.O_RDONLY | os.O_NOFOLLOW,
    )
    validate_lock_descriptor(descriptor, lock_file)
    return descriptor


@contextmanager
def config_lock(config_paths: ConfigPaths, exclusive: bool) -> Iterator[None]:
    """Acquire an advisory lock on the config lock file.

    Uses ``fcntl.flock`` on a sibling lock file opened with
    ``O_NOFOLLOW`` so the lock file cannot be swapped for a symlink
    mid-hold. The descriptor is verified to refer to a regular file before
    locking. Serializes concurrent ``pragma`` invocations so readers
    cannot observe a truncated file and writers cannot lose each
    other's updates.

    Write path (exclusive lock) creates the config directory and the
    lock file on demand. Read path (shared lock) never creates
    on-disk state: it opens an existing lock file for read, and when
    ``config.lock`` is absent it yields without acquiring a lock. The
    absence of the lock file means no concurrent writer could have
    created one, so lock-free reads are safe — and this is the only
    way ``pragma`` stays usable on read-only homes (CI sandboxes,
    restricted NFS mounts, read-only containers).

    Args:
        config_paths: Where the configuration directory and its lock file are.
        exclusive: ``True`` for a writer lock, ``False`` for a shared
            reader lock.

    Yields:
        ``None`` — the caller performs file access while the lock is held.
    """
    if exclusive:
        config_paths.directory.mkdir(parents=True, exist_ok=True)
        descriptor = open_lock_file_for_write(config_paths.lock_file)
    else:
        try:
            descriptor = open_lock_file_for_read(config_paths.lock_file)
        except FileNotFoundError:
            yield
            return

    lock_op = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
    lock_handle = os.fdopen(descriptor, "r+" if exclusive else "r")
    try:
        fcntl.flock(lock_handle.fileno(), lock_op)
        try:
            yield
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
    finally:
        lock_handle.close()


def atomic_write(destination: Path, text: str, mode: int) -> None:
    """Atomically replace ``destination`` with a file holding ``text``.

    The text goes to a temporary file in the same directory, which is
    created readable only by its owner and set to ``mode`` before any text
    is written, is synced to disk, and then replaces ``destination`` in one
    step that survives a power loss. Readers see the previous file or the
    new one, never a partial write; a failed write leaves the previous file
    in place. A symlink at ``destination`` is replaced, not followed.

    Args:
        destination: Path of the file to replace; its directory must exist.
        text: Contents to write.
        mode: Permission bits of the new file.
    """
    descriptor, temporary_path = tempfile.mkstemp(
        prefix=destination.name + ".",
        suffix=".tmp",
        dir=str(destination.parent),
    )
    try:
        with os.fdopen(descriptor, "w") as temporary_handle:
            os.fchmod(temporary_handle.fileno(), mode)
            temporary_handle.write(text)
            temporary_handle.flush()
            os.fsync(temporary_handle.fileno())
        os.replace(temporary_path, destination)
    except Exception:
        try:
            os.unlink(temporary_path)
        except OSError:
            pass
        raise

    fsync_directory(destination.parent)


def fsync_directory(directory: Path) -> None:
    """Flush a directory's metadata so a rename is durable on crash.

    Opens the directory with ``O_RDONLY | O_DIRECTORY`` and calls
    ``os.fsync`` on its descriptor. Silently ignores platforms where the
    syscall is not supported (Windows) — the call is defensive
    hardening, not a correctness requirement on every OS.

    Args:
        directory: Directory whose metadata should be flushed.
    """
    try:
        directory_descriptor = os.open(str(directory), os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return

    try:
        os.fsync(directory_descriptor)
    except OSError:
        pass
    finally:
        os.close(directory_descriptor)


def load_config() -> PragmaConfig:
    """Load the config file under a shared lock.

    Read path: never creates any on-disk state. If the config file
    does not exist, returns built-in defaults without touching the
    filesystem. This keeps the CLI usable on read-only home
    directories (CI sandboxes, read-only containers, restricted NFS
    mounts).

    Returns:
        PragmaConfig with contexts loaded from file, or default if not found.

    Raises:
        MalformedConfigError: If the config file exists but is corrupted.
    """  # noqa: DOC502
    config_paths = resolve_config_paths()

    if not config_paths.config_file.exists():
        return default_config()

    with config_lock(config_paths, exclusive=False):
        if not config_paths.config_file.exists():
            return default_config()
        text = config_paths.config_file.read_text()

    return parse_config_text(text, config_paths.config_file)


@contextmanager
def update_config() -> Iterator[PragmaConfig]:
    """Atomically read-modify-write the CLI config file.

    Acquires an exclusive advisory lock for the entire
    read-modify-write window so that concurrent
    ``pragma config set-context`` / ``pragma projects use`` invocations
    cannot lose updates or observe a truncated file.

    Yields:
        Mutable PragmaConfig that will be persisted on context exit.

    Raises:
        MalformedConfigError: If the existing file is corrupted.
    """  # noqa: DOC502
    config_paths = resolve_config_paths()

    with config_lock(config_paths, exclusive=True):
        if config_paths.config_file.exists():
            text = config_paths.config_file.read_text()
            config = parse_config_text(text, config_paths.config_file)
        else:
            config = default_config()

        yield config

        atomic_write(config_paths.config_file, yaml.safe_dump(config.model_dump()), 0o644)


def get_current_context(context_name: str | None = None) -> tuple[str, ContextConfig]:
    """Get context name and configuration.

    Args:
        context_name: Explicit context name. If None, uses current context from config.

    Returns:
        Tuple of (context_name, context_config).

    Raises:
        UnknownContextError: If the context is not in the configuration.
    """  # noqa: DOC502
    config = load_config()

    if context_name is None:
        context_name = config.current_context

    return context_name, select_context(config, context_name)


def select_context(config: PragmaConfig, context_name: str) -> ContextConfig:
    """Select a context from a loaded configuration.

    Args:
        config: Loaded configuration.
        context_name: Name of the context to select.

    Returns:
        The context's configuration, the same object ``config`` holds.

    Raises:
        UnknownContextError: If the context is not in the configuration.
    """  # noqa: DOC502
    check_context_exists(config, context_name)
    return config.contexts[context_name]


def check_context_exists(config: PragmaConfig, context_name: str) -> None:
    """Check that a context is in a loaded configuration.

    Args:
        config: Loaded configuration.
        context_name: Name of the context to check.

    Raises:
        UnknownContextError: If the context is not in the configuration.
    """
    if context_name not in config.contexts:
        raise UnknownContextError(context_name, config.contexts)


def is_valid_api_url(url: str) -> bool:
    """Tell whether a URL can serve as a context's API URL.

    Args:
        url: URL to check.

    Returns:
        ``True`` if it is an ``http://`` or ``https://`` URL with a host.
    """
    try:
        parsed = httpx.URL(url)
        host = parsed.host
    except (httpx.InvalidURL, UnicodeError):
        return False

    return parsed.scheme in ("http", "https") and bool(host)
