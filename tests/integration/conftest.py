"""Fixtures of the integration tests: a command runner isolated from the caller's configuration and environment."""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

import pytest
from typer.testing import CliRunner


UNSET_VARIABLES = (
    "PRAGMA_AUTH_TOKEN",
    "PRAGMA_CONTEXT",
    "PRAGMA_PROJECT",
    "PRAGMA_API_URL",
    "PRAGMA_PROVIDER_TEMPLATE",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
    "FORCE_COLOR",
    "TTY_COMPATIBLE",
)
"""Variables a command run never sees: credentials, context and project overrides, proxies and forced color."""

CONTEXT_TOKEN_PREFIX = "PRAGMA_AUTH_TOKEN_"
"""Prefix of the per-context token variables, ``PRAGMA_AUTH_TOKEN_<context>``."""

TERMINAL_VARIABLES = {"COLUMNS": "80", "NO_COLOR": "1", "TERM": "dumb"}
"""Terminal settings pinned so Rich renders plain, deterministic output."""


def build_isolated_environment(config_home: Path, variable_names: Iterable[str]) -> dict[str, str | None]:
    """Build the environment overrides that isolate a command run.

    Args:
        config_home: Directory ``XDG_CONFIG_HOME`` points at, so the
            configuration directory is ``config_home / "pragma"``.
        variable_names: Names of the variables in the caller's environment,
            scanned for per-context tokens.

    Returns:
        Overrides for ``CliRunner``: ``None`` unsets a variable.
    """
    context_tokens = [name for name in variable_names if name.startswith(CONTEXT_TOKEN_PREFIX)]

    return {
        **dict.fromkeys([*UNSET_VARIABLES, *context_tokens]),
        **TERMINAL_VARIABLES,
        "XDG_CONFIG_HOME": str(config_home),
    }


@pytest.fixture
def runner(tmp_path: Path) -> CliRunner:
    """Provide a runner whose commands keep their configuration under ``tmp_path / "pragma"``.

    Args:
        tmp_path: The test's temporary directory, used as ``XDG_CONFIG_HOME``.

    Returns:
        A runner that keeps stdout and stderr apart and runs every command
        in the isolated environment.
    """
    return CliRunner(mix_stderr=False, env=build_isolated_environment(tmp_path, os.environ))
