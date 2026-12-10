"""Integration tests of the account commands, stopped before any request reaches the API."""

from pathlib import Path

from typer.testing import CliRunner

from pragma_cli.main import app


def test_declined_deletion_cancels(runner: CliRunner, tmp_path: Path):
    """Declining the deletion prompt cancels with success after the warning, authenticated by the stored credential."""
    credentials_file = tmp_path / "pragma" / "credentials"
    credentials_file.parent.mkdir()
    credentials_file.write_text("default=token.default\n")

    result = runner.invoke(app, ["accounts", "delete"], input="n\n")

    assert (result.exit_code, result.stdout, result.stderr) == (
        0,
        "Delete your account? [y/N]: n\n",
        "This permanently deletes your Pragmatiks account. You leave every organization \n"
        "you belong to. It cannot be undone.\n"
        "Cancelled.\n",
    )
