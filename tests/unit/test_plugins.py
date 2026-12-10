"""Unit tests of which plugins mount as top-level commands and which are skipped."""

from typing import Never

import pytest
import typer

from pragma_cli.plugins import derive_registered_names, mount_plugins


def raise_import_error() -> Never:
    """Fail the way loading a plugin whose module cannot be imported fails.

    Raises:
        ImportError: Always.
    """
    raise ImportError("No module named 'missing_plugin'")


def run_command() -> None:
    """Stand for a plain function a plugin registers where a Typer app belongs."""


def test_registered_names_omit_unnamed_commands():
    """The app's named groups with its named commands count as registered, an unnamed command does not."""
    app = typer.Typer()
    app.add_typer(typer.Typer(), name="auth")
    app.command(name="login")(run_command)
    app.command()(run_command)

    assert derive_registered_names(app) == {"auth", "login"}


def test_taken_name_skips_without_loading(caplog: pytest.LogCaptureFixture):
    """A registered name, or one an earlier plugin mounted under, is skipped before its plugin loads."""
    app = typer.Typer()
    auth = typer.Typer()
    first = typer.Typer()
    app.add_typer(auth, name="auth")
    plugins = [
        ("auth", raise_import_error),
        ("lint", lambda: first),
        ("lint", raise_import_error),
    ]

    mount_plugins(app, plugins)

    assert [(group.name, group.typer_instance) for group in app.registered_groups] == [("auth", auth), ("lint", first)]
    assert caplog.messages == [
        "Plugin 'auth' conflicts with an already-registered command, skipping",
        "Plugin 'lint' conflicts with an already-registered command, skipping",
    ]


def test_load_failure_frees_the_name(caplog: pytest.LogCaptureFixture):
    """A plugin that fails to load is skipped with its traceback, leaving its name to the next plugin."""
    app = typer.Typer()
    second = typer.Typer()

    mount_plugins(app, [("lint", raise_import_error), ("lint", lambda: second)])

    assert [(group.name, group.typer_instance) for group in app.registered_groups] == [("lint", second)]
    assert caplog.messages == ["Failed to load pragma plugin 'lint'"]
    assert "ImportError: No module named 'missing_plugin'" in caplog.text


def test_non_typer_value_is_skipped(caplog: pytest.LogCaptureFixture):
    """A plugin that loads to something other than a Typer app is skipped with a warning naming its type."""
    app = typer.Typer()

    mount_plugins(app, [("plain", lambda: run_command)])

    assert app.registered_groups == []
    assert caplog.messages == ["Plugin 'plain' resolved to function, expected typer.Typer"]
