"""Integration tests of the root command, invoked in process."""

from importlib.metadata import version

from typer.testing import CliRunner

from pragma_cli.main import app


def test_version_prints_installed_version(runner: CliRunner):
    """The version option prints the installed CLI version and exits 0 before reading any configuration."""
    result = runner.invoke(app, ["--version"])

    assert (result.exit_code, result.output) == (0, f"pragma {version('pragmatiks-cli')}\n")
