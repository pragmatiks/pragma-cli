"""Unit tests of how provider version statuses are shown."""

from pragma_sdk import VersionStatus

from pragma_cli.commands.provider_output import format_version_status


def test_version_status_colors():
    """A published version shows green, a failed one red and an unsettled one yellow, its label escaped."""
    assert [
        format_version_status(VersionStatus.PUBLISHED, "published"),
        format_version_status(VersionStatus.FAILED, "failed"),
        format_version_status(VersionStatus.QUEUED, "waiting for [the] provider host"),
    ] == ["[green]published[/green]", "[red]failed[/red]", "[yellow]waiting for \\[the] provider host[/yellow]"]
