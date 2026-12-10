"""Integration tests of the project commands that use only the config file, in a temporary configuration directory."""

from pathlib import Path

from typer.testing import CliRunner

from pragma_cli.config import parse_config_text
from pragma_cli.main import app


TWO_CONTEXTS = (
    "current_context: default\n"
    "contexts:\n"
    "  default:\n"
    "    api_url: https://api.pragmatiks.io\n"
    "    project: demo\n"
    "  staging:\n"
    "    api_url: https://api.staging.pragmatiks.io\n"
)
"""A config file whose current context defaults to project ``demo`` and whose ``staging`` context has no project."""


def write_config(config_home: Path) -> Path:
    """Write the two-context config file under the configuration directory.

    Args:
        config_home: Directory ``XDG_CONFIG_HOME`` points at.

    Returns:
        The config file.
    """
    config_file = config_home / "pragma" / "config"
    config_file.parent.mkdir()
    config_file.write_text(TWO_CONTEXTS)
    return config_file


def test_use_writes_selected_context(runner: CliRunner, tmp_path: Path):
    """``projects use`` sets the project of the context ``--context`` selects, leaving the current context alone."""
    config_file = write_config(tmp_path)

    result = runner.invoke(app, ["--context", "staging", "projects", "use", "p1"])

    written = parse_config_text(config_file.read_text(), config_file)
    assert (result.exit_code, result.stdout, result.stderr) == (0, "Current project for context 'staging': p1\n", "")
    assert {name: context.project for name, context in written.contexts.items()} == {"default": "demo", "staging": "p1"}


def test_current_reports_override(runner: CliRunner, tmp_path: Path):
    """``projects current`` shows the ``--project`` override with its source and warns that it hides the default."""
    write_config(tmp_path)

    result = runner.invoke(app, ["--project", "sandbox", "projects", "current"])

    assert (result.exit_code, result.stdout, result.stderr) == (
        0,
        "sandbox (source: --project flag)\n",
        "Warning: context 'default' default project is 'demo'; commands use 'sandbox' from --project flag.\n",
    )
