"""Discover and mount Typer subcommands registered via pragma.commands entry-point group."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from importlib.metadata import entry_points

import typer


logger = logging.getLogger(__name__)

PLUGIN_GROUP = "pragma.commands"
"""Entry-point group a package registers its Typer app under to add a top-level command."""


def load_plugins(app: typer.Typer) -> None:
    """Mount every Typer subcommand registered for the pragma.commands group.

    Each discovered entry point loads to a Typer instance and is mounted as
    a top-level subcommand under its entry-point name. Broken plugins
    (import failures, non-Typer values) log a warning and are skipped, so the
    host CLI never crashes because a plugin is malformed.

    Args:
        app: Root Typer application to receive plugin subcommands.
    """
    mount_plugins(app, ((entry.name, entry.load) for entry in entry_points(group=PLUGIN_GROUP)))


def derive_registered_names(app: typer.Typer) -> set[str]:
    """Collect the names a plugin may not take because the app already uses them.

    Args:
        app: Root Typer application.

    Returns:
        The names of the app's registered groups and commands, leaving out
        any whose name is None.
    """
    registered_names = {group.name for group in app.registered_groups if group.name is not None}
    registered_names.update(command.name for command in app.registered_commands if command.name is not None)
    return registered_names


def mount_plugins(app: typer.Typer, plugins: Iterable[tuple[str, Callable[[], object]]]) -> None:
    """Mount each plugin as a top-level subcommand under its name, in order.

    A plugin whose name the app already uses, or a plugin mounted before
    it took, logs a warning and is skipped without being loaded. A plugin that
    fails to load or loads to something other than a Typer app is skipped
    too, and leaves its name free for a later plugin.

    Args:
        app: Root Typer application to receive plugin subcommands.
        plugins: Each plugin's name and the callable that loads its value.
    """
    taken_names = derive_registered_names(app)

    for name, load in plugins:
        if name in taken_names:
            logger.warning("Plugin %r conflicts with an already-registered command, skipping", name)
            continue

        subcommand = resolve_plugin(name, load)

        if subcommand is None:
            continue

        app.add_typer(subcommand, name=name)
        taken_names.add(name)


def resolve_plugin(name: str, load: Callable[[], object]) -> typer.Typer | None:
    """Load a plugin's value and accept it only when it is a Typer app.

    A load failure or a value of another type logs a warning instead of
    raising, so a malformed plugin never stops the host CLI.

    Args:
        name: The plugin's name, for the warnings.
        load: Callable that loads the plugin's value.

    Returns:
        The plugin's Typer app, or None when loading failed or the value is
        not a Typer app.
    """
    try:
        subcommand = load()
    except Exception:
        logger.warning("Failed to load pragma plugin %r", name, exc_info=True)
        return None

    if not isinstance(subcommand, typer.Typer):
        logger.warning(
            "Plugin %r resolved to %s, expected typer.Typer",
            name,
            type(subcommand).__name__,
        )
        return None

    return subcommand
