"""Integration tests of the config commands against a config file in a temporary configuration directory."""

from pathlib import Path

from typer.testing import CliRunner

from pragma_cli.main import app


def test_blank_config_file_reads_as_default_context(runner: CliRunner, tmp_path: Path):
    """A config file holding only whitespace reads as the built-in default context."""
    config_file = tmp_path / "pragma" / "config"
    config_file.parent.mkdir()
    config_file.write_text("  \n\t\n")

    result = runner.invoke(app, ["config", "current-context"])

    assert (result.exit_code, result.stdout, result.stderr) == (
        0,
        "Current context: default\n"
        "API URL: https://api.pragmatiks.io\n"
        "Auth URL: https://app.pragmatiks.io\n"
        "Project: none set\n",
        "",
    )
