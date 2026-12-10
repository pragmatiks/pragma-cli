"""Integration tests of building a command's client from the config file in a temporary configuration directory."""

from pathlib import Path

from typer.testing import CliRunner

from pragma_cli.main import app


def test_invalid_api_url_is_input_error(runner: CliRunner, tmp_path: Path):
    """A context whose API URL is not http or https fails the command as an input error naming the fix."""
    config_file = tmp_path / "pragma" / "config"
    config_file.parent.mkdir()
    config_file.write_text("current_context: default\ncontexts:\n  default:\n    api_url: ftp://api.pragmatiks.io\n")

    result = runner.invoke(app, ["api-keys", "list"])

    assert (result.exit_code, result.stdout, result.stderr) == (
        2,
        "",
        "Error: The API URL 'ftp://api.pragmatiks.io' of context 'default' is not an \n"
        "http:// or https:// URL with a host.\n"
        "Fix it with 'pragma config set-context default --api-url <url>'.\n",
    )
