"""Unit tests of resource ID checking and parsing, and optional value formatting."""

import pytest

from pragma_cli.helpers import format_optional_value, parse_resource_id, validate_resource_id_segments


def test_resource_id_splits_into_provider_resource_name():
    """A four-segment ID splits into the organization-qualified provider, the resource type and the name."""
    assert parse_resource_id("acme/aws/bucket/logs") == ("acme/aws", "bucket", "logs")


def test_resource_id_without_four_segments_is_rejected():
    """An ID that is not four non-empty segments is rejected, naming the expected shape."""
    with pytest.raises(ValueError, match="acme/aws/bucket. Expected 'org/provider/resource/name'"):
        validate_resource_id_segments("acme/aws/bucket")


def test_optional_value_formatting():
    """A value is shown with its Rich markup escaped; a missing or empty value is shown as a dim dash."""
    assert [format_optional_value(value) for value in ("[bold]", None, "")] == [
        "\\[bold]",
        "[dim]-[/dim]",
        "[dim]-[/dim]",
    ]
