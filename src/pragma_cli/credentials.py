"""Stored credentials and the token a client authenticates with."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pragma_cli.config import atomic_write


if TYPE_CHECKING:
    from pathlib import Path

    from pragma_sdk import PragmaClient


def extract_client_token(client: PragmaClient) -> str | None:
    """Extract the bearer token a client authenticates with.

    Args:
        client: SDK client instance.

    Returns:
        The client's token, or None when it has no credentials.
    """
    return client.auth_token


def parse_credentials_text(text: str) -> dict[str, str]:
    """Parse the credentials file's ``<context>=<token>`` lines.

    Args:
        text: The credentials file's contents.

    Returns:
        Each context name with its token, both stripped of surrounding
        whitespace. Blank lines, ``#`` comments, lines without ``=`` and
        entries with an empty context name are skipped; a token may itself
        hold ``=``.
    """
    credentials: dict[str, str] = {}

    for line in text.splitlines():
        name, separator, token = line.partition("=")
        context_name = name.strip()

        if not separator or not context_name or context_name.startswith("#"):
            continue

        credentials[context_name] = token.strip()

    return credentials


def write_credentials(credentials_file: Path, credentials: dict[str, str]) -> None:
    """Replace the credentials file with each context's token, readable only by its owner.

    The new file has mode 0600 from the moment it is created, so no other
    user can read a token, even briefly. It replaces the credentials file
    in one step: a failed write keeps the previous file, and a symlink at
    ``credentials_file`` is replaced, not followed.

    Args:
        credentials_file: Path of the credentials file; its directory must
            exist.
        credentials: Each context name with its token.
    """
    atomic_write(
        credentials_file,
        "".join(f"{context_name}={token}\n" for context_name, token in credentials.items()),
        0o600,
    )


def save_credentials(credentials_file: Path, token: str, context_name: str = "default") -> None:
    """Save a context's session token to the credentials file, keeping every other context's token.

    The credentials file is replaced in one step and is readable only by
    its owner (mode 0600); a symlink at ``credentials_file`` is replaced,
    not followed. The configuration directory, when this call creates it,
    is readable only by its owner (mode 0700).

    Args:
        credentials_file: Path of the credentials file.
        token: Session token to save.
        context_name: Context to save the token under.

    Raises:
        OSError: If the credentials file or its directory cannot be read,
            created or written.
    """  # noqa: DOC502
    credentials_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

    credentials = {}

    if credentials_file.exists():
        credentials = parse_credentials_text(credentials_file.read_text())

    credentials[context_name] = token
    write_credentials(credentials_file, credentials)


def clear_credentials(credentials_file: Path, context_name: str | None = None) -> None:
    """Clear one context's session token from the credentials file, or every context's.

    A missing credentials file is a no-op. The file is deleted when no
    token remains.

    Args:
        credentials_file: Path of the credentials file.
        context_name: Context whose token to clear, or None for every
            context.

    Raises:
        OSError: If the credentials file cannot be read, written or
            deleted.
    """  # noqa: DOC502
    if not credentials_file.exists():
        return

    if context_name is None:
        credentials_file.unlink()
        return

    credentials = parse_credentials_text(credentials_file.read_text())
    credentials.pop(context_name, None)

    if credentials:
        write_credentials(credentials_file, credentials)
    else:
        credentials_file.unlink()
