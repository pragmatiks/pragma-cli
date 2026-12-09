"""Unit tests of how provider commands check names and show catalog entries, versions and installations."""

from datetime import UTC, datetime

import click
import pytest
import typer
from pragma_sdk import ProviderInstallation, ProviderInstallationEvent, ProviderModel, ProviderVersion, VersionStatus

from pragma_cli.commands.providers import (
    AWAITING_WHEEL_HINT,
    build_installation_record,
    format_history_transition,
    format_installation_state,
    format_package,
    format_running_installation_operation,
    format_target_version,
    format_version_message,
    format_wheel_digest,
    provider_detail_to_dict,
    provider_summary_to_dict,
    validate_provider_name,
)


NOW = datetime(2026, 1, 5, 9, 30, tzinfo=UTC)
"""When the provider, its version and its installation were recorded."""

DASH = "[dim]-[/dim]"
"""The dim dash a table cell shows for a missing value."""

PROVIDER = ProviderModel.model_validate({
    "prefix": "acme",
    "name": "storage",
    "display_name": "Storage",
    "description": "Buckets and their policies.",
    "author": {"organization_id": "org-1", "display_name": "Acme"},
    "tags": ["storage"],
    "latest_version": "1.2.0",
    "install_count": 3,
    "readme": "# Storage",
    "created_at": NOW,
    "updated_at": NOW,
})
"""A provider in the catalog."""

VERSION = ProviderVersion(
    prefix="acme",
    name="storage",
    version="1.2.0",
    distribution_name="acme-storage",
    status=VersionStatus.AWAITING_WHEEL,
    created_at=NOW,
    updated_at=NOW,
)
"""A version of the provider waiting for its wheel, without a message of its own."""


def build_command_context(*, resilient_parsing: bool) -> typer.Context:
    """Build the context of a command being parsed.

    Args:
        resilient_parsing: Whether the command line is parsed for shell completion.

    Returns:
        The context.
    """
    return typer.Context(click.Command("install"), resilient_parsing=resilient_parsing)


def build_installation(
    *, operation_running: bool, operation_type: str | None, operation_version: str | None
) -> ProviderInstallation:
    """Build an installed provider with its latest operation.

    Args:
        operation_running: Whether the operation still runs.
        operation_type: The operation's type, or None when there is none.
        operation_version: The version the operation targets, or None.

    Returns:
        The installation.
    """
    return ProviderInstallation.model_validate({
        "prefix": "acme",
        "name": "storage",
        "installed_version": "1.2.0",
        "config": {"region": "eu-west-1"},
        "installed_at": NOW,
        "created_at": NOW,
        "updated_at": NOW,
        "lifecycle_state": "ready",
        "operation_type": operation_type,
        "operation_version": operation_version,
        "operation_running": operation_running,
    })


def build_event(from_state: str | None, to_state: str) -> ProviderInstallationEvent:
    """Build an installation history entry.

    Args:
        from_state: The state the installation left, or None for its first entry.
        to_state: The state the installation entered.

    Returns:
        The history entry.
    """
    return ProviderInstallationEvent.model_validate({
        "from_state": from_state,
        "to_state": to_state,
        "occurred_at": NOW,
    })


def test_resilient_provider_name():
    """While completing a command line, any provider name passes unchecked."""
    assert validate_provider_name(build_command_context(resilient_parsing=True), "storage") == "storage"


def test_unqualified_provider_name_is_rejected():
    """A provider name not namespaced by an organization is rejected, naming the expected shape."""
    with pytest.raises(typer.BadParameter, match="must be 'org/name', got 'storage'."):
        validate_provider_name(build_command_context(resilient_parsing=False), "storage")


def test_qualified_provider_name():
    """An ``org/name`` provider name passes unchanged."""
    assert validate_provider_name(build_command_context(resilient_parsing=False), "acme/storage") == "acme/storage"


def test_awaiting_wheel_message():
    """A version waiting for its wheel, without a message of its own, shows how to finish its publish."""
    assert format_version_message(VERSION) == AWAITING_WHEEL_HINT


def test_package_cells():
    """A missing package shows a dash, a declared one escaped."""
    assert [format_package(package) for package in (None, "acme_storage")] == [DASH, "acme_storage"]


def test_wheel_digest_cells():
    """A missing digest shows a dash, a declared one shortened to twelve characters."""
    assert [format_wheel_digest(digest) for digest in (None, "0123456789abcdef" * 4)] == [DASH, "0123456789ab"]


def test_target_version_cells():
    """A missing target version shows a dash, a given one prefixed with v."""
    assert [format_target_version(version) for version in (None, "3.0.0")] == [DASH, "v3.0.0"]


def test_installation_states():
    """An installation state shows its label in its color, yellow during an operation, or a dash when missing."""
    assert [format_installation_state(state) for state in (None, "ready", "failed", "deleting", "swapping")] == [
        DASH,
        "[green]Running[/green]",
        "[red]Failed[/red]",
        "[dim]Uninstalling[/dim]",
        "[yellow]Switching[/yellow]",
    ]


def test_settled_installation_operation():
    """A settled operation shows a dash in the installed table."""
    installation = build_installation(operation_running=False, operation_type="upgrade", operation_version="3.0.0")

    assert format_running_installation_operation(installation) == DASH


def test_running_installation_operations():
    """A running operation shows its label and its target version when it has one."""
    operations = (("start", "3.0.0"), ("upgrade", None), (None, None))
    installations = [
        build_installation(operation_running=True, operation_type=operation_type, operation_version=operation_version)
        for operation_type, operation_version in operations
    ]

    assert [format_running_installation_operation(installation) for installation in installations] == [
        "restart v3.0.0",
        "upgrade",
        DASH,
    ]


def test_history_transitions():
    """A history entry shows the labels of the states it moved between, or the entered one alone."""
    events = (build_event(None, "pending"), build_event("swapping", "ready"), build_event("deleting", "uninstalled"))

    assert [format_history_transition(event) for event in events] == [
        "Queued",
        "Switching -> Running",
        "Uninstalling -> Uninstalled",
    ]


def test_provider_summary():
    """A catalog entry's summary carries its identity, description, author, tags, latest version and install count."""
    summary = provider_summary_to_dict(PROVIDER)
    author = summary.pop("author")

    assert (author["organization_id"], author["display_name"], summary) == (
        "org-1",
        "Acme",
        {
            "prefix": "acme",
            "name": "storage",
            "canonical": "acme/storage",
            "display_name": "Storage",
            "description": "Buckets and their policies.",
            "tags": ["storage"],
            "latest_version": "1.2.0",
            "install_count": 3,
        },
    )


def test_provider_detail():
    """A provider's detail adds its readme, its timestamps and the records of its versions."""
    detail = provider_detail_to_dict(PROVIDER, [VERSION])

    assert (detail["readme"], detail["created_at"], detail["updated_at"], detail["versions"]) == (
        "# Storage",
        "2026-01-05T09:30:00+00:00",
        "2026-01-05T09:30:00+00:00",
        [VERSION.model_dump(mode="json")],
    )


def test_installation_record():
    """An installation's record leaves out its config and its record timestamps."""
    installation = build_installation(operation_running=True, operation_type="upgrade", operation_version="3.0.0")

    assert build_installation_record(installation) == {
        "prefix": "acme",
        "name": "storage",
        "canonical": "acme/storage",
        "installed_version": "1.2.0",
        "installed_at": "2026-01-05T09:30:00Z",
        "lifecycle_state": "ready",
        "operation_type": "upgrade",
        "operation_version": "3.0.0",
        "failure_message": None,
        "operation_running": True,
        "blockers": [],
    }
