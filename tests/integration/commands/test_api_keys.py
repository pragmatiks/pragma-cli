"""Integration tests of the API key commands, stopped before any request reaches the API."""

from typer.testing import CliRunner

from pragma_cli.main import app


def test_declined_revoke_cancels(runner: CliRunner):
    """Declining the revoke prompt cancels with success, authenticated by the ``--token`` flag alone."""
    result = runner.invoke(app, ["--token", "token.flag", "api-keys", "revoke", "ak_1"], input="n\n")

    assert (result.exit_code, result.stdout, result.stderr) == (
        0,
        "Revoke the API key ak_1? [y/N]: n\n",
        "Cancelled.\n",
    )
