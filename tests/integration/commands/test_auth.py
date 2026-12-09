"""Integration tests of the auth commands against a credentials file in a temporary configuration directory."""

import stat
from pathlib import Path

from typer.testing import CliRunner

from pragma_cli.main import app


def test_logout_rewrites_credentials_owner_only(runner: CliRunner, tmp_path: Path):
    """Logging out of one context replaces a 0644 credentials file with a new 0600 one keeping every other token."""
    credentials_file = tmp_path / "pragma" / "credentials"
    credentials_file.parent.mkdir()
    credentials_file.write_text("default=token.default\nstaging=token.staging\nproduction=token.production\n")
    credentials_file.chmod(0o644)
    previous_inode = credentials_file.stat().st_ino

    result = runner.invoke(app, ["auth", "logout", "--context", "staging"])

    credentials_status = credentials_file.stat()

    assert (
        result.exit_code,
        result.stdout,
        result.stderr,
        credentials_file.read_text(),
        stat.S_IMODE(credentials_status.st_mode),
        credentials_status.st_ino == previous_inode,
    ) == (
        0,
        "✓ Cleared credentials for context 'staging'\n",
        "",
        "default=token.default\nproduction=token.production\n",
        0o600,
        False,
    )
