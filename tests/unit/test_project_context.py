"""Unit tests of how the effective project and its overrides of the context default are shown."""

import click

from pragma_cli.project_context import (
    EffectiveProject,
    ProjectSource,
    build_project_override_notice,
    build_project_override_warning,
    extract_context_name,
    format_effective_project,
)


FLAG_PROJECT = EffectiveProject(project="staging", source=ProjectSource.FLAG)
"""A project the ``--project`` flag sets."""

ENVIRONMENT_PROJECT = EffectiveProject(project="staging", source=ProjectSource.ENVIRONMENT)
"""A project ``PRAGMA_PROJECT`` sets."""

UNOVERRIDDEN_PROJECTS = (
    None,
    EffectiveProject(project="demo", source=ProjectSource.CONTEXT),
    EffectiveProject(project="demo", source=ProjectSource.FLAG),
)
"""Effective projects that leave the ``demo`` context default in place: none, the default, or a flag naming it."""


def build_root_context(stored: object) -> click.Context:
    """Build the root context of a ``pragma`` invocation.

    Args:
        stored: The object the root callback stored on the context.

    Returns:
        The root context.
    """
    return click.Context(click.Command("pragma"), obj=stored)


def test_effective_project_formatting():
    """The effective project is shown with its source, or as none set."""
    assert [format_effective_project(effective) for effective in (FLAG_PROJECT, None)] == [
        "staging (source: --project flag)",
        "none set",
    ]


def test_override_warning():
    """A project overriding the context default is warned about, naming both and the override's source."""
    assert build_project_override_warning("default", "demo", ENVIRONMENT_PROJECT) == (
        "[yellow]Warning:[/yellow] context 'default' default project is 'demo'; "
        "commands use 'staging' from PRAGMA_PROJECT env var."
    )


def test_no_override_warning():
    """No warning is built while commands use the context default."""
    assert [build_project_override_warning("default", "demo", effective) for effective in UNOVERRIDDEN_PROJECTS] == [
        None,
        None,
        None,
    ]


def test_override_notice():
    """A project overriding the context default is noticed, naming a missing default as none set."""
    assert build_project_override_notice("default", None, FLAG_PROJECT) == (
        "Using project 'staging' (source: --project flag; context 'default' default is none set)"
    )


def test_no_override_notice():
    """No notice is built while commands use the context default."""
    assert [build_project_override_notice("default", "demo", effective) for effective in UNOVERRIDDEN_PROJECTS] == [
        None,
        None,
        None,
    ]


def test_context_name_without_command_context():
    """Without a command context, the configured current context applies."""
    assert extract_context_name(None) is None


def test_context_name_from_root_callback():
    """A subcommand reads the context name its root callback stored."""
    subcommand_context = click.Context(click.Command("list"), parent=build_root_context({"context": "production"}))

    assert extract_context_name(subcommand_context) == "production"


def test_context_name_from_parameter():
    """Before the root callback stores anything, the context name is read from the ``--context`` parameter."""
    root_context = build_root_context(None)
    root_context.params["context"] = "production"

    assert extract_context_name(root_context) == "production"
