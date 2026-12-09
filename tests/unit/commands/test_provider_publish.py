"""Unit tests of what the publish flow and its admission watch decide and print."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from pragma_sdk import DeclaredProviderVersion, ProviderVersion, UploadError, VersionStatus

from pragma_cli.commands.provider_publish import (
    UPLOADED_WHEEL_LABEL,
    build_publish_document,
    build_republish_command,
    build_wait_command,
    compute_watch_end,
    format_declaration_interruption,
    format_published_version,
    format_resumed_watch_status_label,
    format_spinner_description,
    format_upload_failure,
    format_watch_failure_reason,
    format_watched_status_label,
    format_wheel_size,
    is_replaced_publish,
)


NOW = datetime(2026, 1, 5, 9, 30, tzinfo=UTC)
"""The wall-clock time the watch reads the clocks at."""

OPERATION_ID = "op-1"
"""The operation id of the watched publish."""

VERSION_FIELDS = {
    "prefix": "acme",
    "name": "storage",
    "version": "1.2.0",
    "distribution_name": "acme-storage",
    "status": VersionStatus.QUEUED,
    "operation_id": OPERATION_ID,
    "created_at": NOW,
    "updated_at": NOW,
}
"""The fields of a version the watched publish declared, waiting for the provider host."""

UPLOAD_ADDRESS = {"url": "https://storage.example.com/wheel", "headers": {}, "expires_at": NOW + timedelta(hours=1)}
"""The signed address a declaration returns for the wheel's upload."""

TIMEOUT = httpx.ReadTimeout("timed out")
"""A request the API did not answer in time."""


def build_version(**fields: object) -> ProviderVersion:
    """Build a version as the API returns it.

    Args:
        **fields: Fields that differ from ``VERSION_FIELDS``.

    Returns:
        The version.
    """
    return ProviderVersion.model_validate({**VERSION_FIELDS, **fields})


def build_declared_version(upload_address: dict | None) -> DeclaredProviderVersion:
    """Build the version as the watched publish's declaration returned it, waiting for its wheel.

    Args:
        upload_address: The address the wheel is uploaded to, or None when
            Pragmatiks already holds the wheel.

    Returns:
        The declared version.
    """
    fields = {**VERSION_FIELDS, "status": VersionStatus.AWAITING_WHEEL, "wheel_upload": upload_address}

    return DeclaredProviderVersion.model_validate(fields)


def test_watch_end_without_deadline():
    """Before the provider host takes the version, the watch waits its minimum from when it started."""
    assert compute_watch_end(build_version(), 100.0, now=NOW, monotonic_now=400.0) == 250.0


def test_watch_end_with_naive_deadline():
    """A deadline without a timezone is read as UTC, the watch ending its margin after it."""
    version = build_version(operation_deadline_at=datetime(2026, 1, 5, 9, 40))

    assert compute_watch_end(version, 100.0, now=NOW, monotonic_now=400.0) == 1030.0


def test_watch_end_with_deadline():
    """The watch ends its margin after the version's deadline, but never before its minimum."""
    deadlines = (NOW + timedelta(minutes=10), NOW + timedelta(seconds=10))

    assert [
        compute_watch_end(build_version(operation_deadline_at=deadline), 100.0, now=NOW, monotonic_now=200.0)
        for deadline in deadlines
    ] == [830.0, 250.0]


def test_declaration_interruption():
    """A declaration broken off names what interrupted the publish."""
    assert format_declaration_interruption(TIMEOUT) == "Could not finish the publish: the API did not answer in time."


def test_storage_refusal():
    """Storage refusing the wheel is reported as the SDK words it."""
    refusal = UploadError(413, "EntityTooLarge", "ABC123")

    assert (
        format_upload_failure(refusal)
        == "Storage refused the upload (HTTP 413 EntityTooLarge, storage request ABC123)."
    )


def test_watched_status_labels():
    """Awaiting the wheel after this publish uploaded it reads as uploaded; every other status keeps its label."""
    assert [
        format_watched_status_label(build_declared_version(UPLOAD_ADDRESS), VersionStatus.AWAITING_WHEEL),
        format_watched_status_label(build_declared_version(None), VersionStatus.AWAITING_WHEEL),
        format_watched_status_label(build_declared_version(UPLOAD_ADDRESS), VersionStatus.QUEUED),
    ] == [UPLOADED_WHEEL_LABEL, "waiting for the wheel", "waiting for the provider host"]


def test_resumed_watch_status_labels():
    """A resumed watch reads awaiting the wheel as uploaded; every other status keeps its label."""
    assert [
        format_resumed_watch_status_label(status) for status in (VersionStatus.AWAITING_WHEEL, VersionStatus.STAGED)
    ] == [
        UPLOADED_WHEEL_LABEL,
        "wheel received",
    ]


def test_spinner_description():
    """The spinner shows the label capitalized and escaped, followed by an ellipsis."""
    assert format_spinner_description("waiting for [the] wheel") == "Waiting for \\[the] wheel..."


def test_wheel_sizes():
    """A wheel below one megabyte is sized in kilobytes, a larger one in megabytes."""
    assert [format_wheel_size(size) for size in (86_300, 4_100_000)] == ["86.3 KB", "4.1 MB"]


def test_replaced_publish():
    """A version declared under another operation was replaced by another publish."""
    assert [is_replaced_publish(build_version(), operation_id) for operation_id in (OPERATION_ID, "op-2")] == [
        False,
        True,
    ]


def test_publish_document():
    """The publish document carries the watched operation and the version's fields, never its upload address."""
    assert build_publish_document(build_declared_version(UPLOAD_ADDRESS), "op-2") == {
        "operation_id": "op-2",
        "version": build_version(status=VersionStatus.AWAITING_WHEEL).model_dump(mode="json"),
    }


def test_published_version():
    """The published line names the version with its Python, SDK and resource type count."""
    version = build_version(
        status=VersionStatus.PUBLISHED, python_version="3.13", sdk_version="38.1.0", schemas=[{}, {}]
    )

    assert format_published_version(version) == (
        "[green]Published[/green] acme/storage 1.2.0 — Python 3.13, SDK 38.1.0, 2 resource types"
    )


def test_transport_watch_failure():
    """A read the API did not answer stops the watch with what kept it from answering."""
    assert format_watch_failure_reason(TIMEOUT) == "the API did not answer in time"


def test_other_watch_failure():
    """Any other failure stops the watch with its message, or its type when it has none."""
    assert [format_watch_failure_reason(error) for error in (RuntimeError("version vanished"), RuntimeError())] == [
        "version vanished",
        "RuntimeError",
    ]


def test_wait_command():
    """The wait command names the watched version and its operation."""
    assert (
        build_wait_command(build_version(), OPERATION_ID) == "pragma providers wait acme/storage 1.2.0 --operation op-1"
    )


def test_republish_command():
    """The republish command sends the same wheel, and the changelog when one was passed, quoted for a shell."""
    wheel_path = Path("dist/acme_storage-1.2.0-py3-none-any.whl")

    assert [build_republish_command(wheel_path, changelog) for changelog in (None, Path("release notes.md"))] == [
        "pragma providers publish --wheel dist/acme_storage-1.2.0-py3-none-any.whl",
        "pragma providers publish --wheel dist/acme_storage-1.2.0-py3-none-any.whl --changelog 'release notes.md'",
    ]
