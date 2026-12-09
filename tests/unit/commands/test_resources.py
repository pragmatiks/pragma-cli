"""Unit tests of how resource commands check their input, plan documents and show resources."""

from datetime import UTC, datetime

import click
import httpx
import pytest
import typer
from pragma_sdk import LifecycleState, LogEntry, ProjectMismatchError, ResourceHistoryEvent

from pragma_cli.commands.resources import (
    build_apply_again_command,
    build_resource_error_details,
    compute_secret_properties,
    format_field_labels,
    format_health,
    format_log_entry,
    format_operation_error,
    format_outputs,
    format_resource_history_transition,
    format_state,
    format_state_color,
    format_timestamp,
    format_vitals_status,
    parse_since,
    resource_payload,
    validate_config_against_schema,
    validate_resource_id,
    validate_resource_path,
    verify_abandoned_options,
)


NOW = datetime(2026, 1, 5, 9, 30, tzinfo=UTC)
"""When the resource's history entries and logs were recorded."""

BUCKET_DOCUMENT = {"provider": "acme/aws", "resource": "bucket", "name": "logs", "config": {"size": 3}}
"""A resource document that declares no project."""

CONFIG_SCHEMA = {"type": "object", "properties": {"size": {"type": "integer"}}}
"""The config schema of the bucket resource type."""


def build_command_context(*, resilient_parsing: bool) -> typer.Context:
    """Build the context of a command being parsed.

    Args:
        resilient_parsing: Whether the command line is parsed for shell completion.

    Returns:
        The context.
    """
    return typer.Context(click.Command("describe"), resilient_parsing=resilient_parsing)


def build_history_event(from_state: LifecycleState | None) -> ResourceHistoryEvent:
    """Build a resource history entry that entered ``ready``.

    Args:
        from_state: The state the resource left, or None for its first entry.

    Returns:
        The history entry.
    """
    return ResourceHistoryEvent(from_state=from_state, to_state=LifecycleState.READY, event_type="apply", timestamp=NOW)


def build_error_response(body: object) -> httpx.Response:
    """Build an API error response carrying a JSON body.

    Args:
        body: The response's JSON body.

    Returns:
        The response.
    """
    return httpx.Response(409, json=body)


def test_project_mismatch_is_refused():
    """A document declaring another project is refused, naming both projects."""
    with pytest.raises(ProjectMismatchError, match="belongs to project 'other'"):
        resource_payload({**BUCKET_DOCUMENT, "project_id": "other"}, "demo")


def test_payload_scoped_to_project():
    """A document declaring no project, or the active one, is scoped to the active project."""
    documents = (BUCKET_DOCUMENT, {**BUCKET_DOCUMENT, "project_id": "demo"})

    assert [resource_payload(document, "demo").model_dump() for document in documents] == [
        {**BUCKET_DOCUMENT, "project_id": "demo"},
        {**BUCKET_DOCUMENT, "project_id": "demo"},
    ]


def test_valid_config():
    """A config matching its schema has no error."""
    assert validate_config_against_schema({"size": 3}, CONFIG_SCHEMA) is None


def test_invalid_config_names_its_path():
    """A config error names the path of the failing value, or the root."""
    assert [validate_config_against_schema(config, CONFIG_SCHEMA) for config in ({"size": "large"}, "large")] == [
        "config.size: 'large' is not of type 'integer'",
        "config.<root>: 'large' is not of type 'object'",
    ]


def test_unchecked_resource_id():
    """While completing a command line, or when not given, a resource ID passes unchecked."""
    assert [
        validate_resource_id(build_command_context(resilient_parsing=True), "logs"),
        validate_resource_id(build_command_context(resilient_parsing=False), None),
    ] == ["logs", None]


def test_valid_resource_id():
    """A four-segment resource ID passes unchanged."""
    context = build_command_context(resilient_parsing=False)

    assert validate_resource_id(context, "acme/aws/bucket/logs") == "acme/aws/bucket/logs"


def test_resilient_resource_path():
    """While completing a command line, any resource path passes unchecked."""
    assert validate_resource_path(build_command_context(resilient_parsing=True), "logs") == "logs"


def test_malformed_resource_path_is_rejected():
    """A resource path of neither three nor four non-empty segments is rejected, naming both shapes."""
    with pytest.raises(typer.BadParameter, match="or 'org/provider/resource/name', got 'acme/aws'."):
        validate_resource_path(build_command_context(resilient_parsing=False), "acme/aws")


def test_resource_paths():
    """A resource type path and a resource path both pass unchanged."""
    context = build_command_context(resilient_parsing=False)
    paths = ("acme/aws/bucket", "acme/aws/bucket/logs")

    assert [validate_resource_path(context, path) for path in paths] == list(paths)


def test_transport_operation_error():
    """An apply the API did not answer names what kept it from answering."""
    assert format_operation_error(httpx.ReadTimeout("timed out")) == "the API did not answer in time"


def test_project_mismatch_operation_error():
    """An apply refused for its project names both projects."""
    mismatch = ProjectMismatchError("demo", "other")

    assert format_operation_error(mismatch) == str(mismatch)


def test_other_operation_error():
    """Any other apply failure names its type and message."""
    error = httpx.TooManyRedirects("Exceeded maximum allowed redirects.")

    assert format_operation_error(error) == "TooManyRedirects: Exceeded maximum allowed redirects."


def test_state_brackets_are_escaped():
    """A state is shown in brackets that Rich prints literally."""
    assert format_state("ready") == "\\[ready]"


def test_state_colors():
    """A state shows in its color, a queued apply named while processing, and an unknown state in white."""
    resources = (
        {"lifecycle_state": "processing", "queued_config": {"size": 4}},
        {"lifecycle_state": "ready", "queued_config": None},
        {"lifecycle_state": "archived"},
    )

    assert [format_state_color(resource) for resource in resources] == [
        "[cyan]processing (apply queued)[/cyan]",
        "[green]ready[/green]",
        "[white]archived[/white]",
    ]


def test_reveal_without_abandoned_is_refused():
    """``--reveal`` without ``--abandoned`` is refused."""
    with pytest.raises(click.UsageError, match="--reveal is accepted only with --abandoned."):
        verify_abandoned_options(abandoned=False, reveal=True, filters={})


def test_abandoned_with_filters_is_refused():
    """``--abandoned`` with filters is refused, naming each given filter."""
    with pytest.raises(click.UsageError, match="--abandoned does not combine with --provider, --tag."):
        verify_abandoned_options(
            abandoned=True, reveal=False, filters={"--provider": "aws", "--tag": ["a"], "--state": None}
        )


def test_abandoned_options_accepted():
    """``--abandoned`` with ``--reveal`` and only empty filters is accepted."""
    verify_abandoned_options(abandoned=True, reveal=True, filters={"--provider": None, "--tag": []})


def test_timestamps():
    """A timestamp is shown to the second with a space for the T, a missing one as None."""
    assert [format_timestamp(timestamp) for timestamp in (None, "2026-01-05T09:30:12.345678Z")] == [
        None,
        "2026-01-05 09:30:12",
    ]


def test_no_outputs():
    """A resource without outputs has no output lines."""
    assert format_outputs(None) is None


def test_output_values():
    """Each output is one line, a field reference shortened and nested values formatted."""
    outputs = {
        "bucket": {"provider": "acme/aws", "resource": "bucket", "name": "logs", "field": "arn"},
        "tags": {"team": "data"},
        "zones": ["a", "b"],
        "size": 3,
    }

    assert (
        format_outputs(outputs)
        == "bucket: acme/aws/bucket/logs#arn\ntags: {'team': 'data'}\nzones: ['a', 'b']\nsize: 3"
    )


def test_health():
    """Health shows in its color, each failed dependency named after it, and an unknown health in white."""
    resources = (
        {"health": "degraded", "degraded_by": [{"resource": "acme/aws/role/writer"}]},
        {"health": "healthy"},
        {"health": "unknown"},
    )

    assert [format_health(resource) for resource in resources] == [
        "[yellow]degraded — acme/aws/role/writer failed[/yellow]",
        "[green]healthy[/green]",
        "[white]unknown[/white]",
    ]


def test_schema_without_properties():
    """A missing schema, or one without a properties object, holds no secret."""
    assert [compute_secret_properties(schema) for schema in (None, {"properties": ["token"]})] == [set(), set()]


def test_secret_properties():
    """A property is secret when it, a definition it references or any of its alternatives is a password."""
    schema = {
        "properties": {
            "password": {"format": "password"},
            "token": {"$ref": "#/$defs/Token"},
            "credentials": {"anyOf": [{"type": "null"}, {"$ref": "#/$defs/Credentials"}]},
            "tree": {"$ref": "#/$defs/Tree"},
            "missing": {"$ref": "#/$defs/Missing"},
            "name": {"type": "string", "oneOf": "string"},
            "count": 3,
        },
        "$defs": {
            "Token": {"format": "password"},
            "Credentials": {"allOf": [{"format": "password"}]},
            "Tree": {"anyOf": [{"$ref": "#/$defs/Tree"}]},
        },
    }

    assert compute_secret_properties(schema) == {"password", "token", "credentials"}


def test_secret_properties_without_definitions():
    """A schema whose definitions are not an object resolves no reference."""
    schema = {"properties": {"token": {"$ref": "#/$defs/Token"}}, "$defs": [{"format": "password"}]}

    assert compute_secret_properties(schema) == set()


def test_field_labels():
    """A field is labelled immutable and secret when it is, and unlabelled otherwise."""
    assert [format_field_labels(key, {"size"}, {"size"}) for key in ("size", "name")] == [
        " [dim]\\[immutable] \\[secret][/dim]",
        "",
    ]


def test_resource_history_transitions():
    """A history entry shows the states it moved between, or the entered one alone."""
    events = (build_history_event(None), build_history_event(LifecycleState.PROCESSING))

    assert [format_resource_history_transition(event) for event in events] == ["ready", "processing -> ready"]


def test_vitals_statuses():
    """Each vitals status shows in its color."""
    assert [format_vitals_status(status) for status in ("nominal", "impaired", "down")] == [
        "[green]nominal[/green]",
        "[yellow]impaired[/yellow]",
        "[red]down[/red]",
    ]


def test_since_timestamps():
    """A ``--since`` timestamp without an offset is read as UTC, one with an offset keeps it."""
    values = ("2026-01-05T09:30:00", "2026-01-05T10:30:00+01:00")

    assert [parse_since(value).isoformat() for value in values] == [
        "2026-01-05T09:30:00+00:00",
        "2026-01-05T10:30:00+01:00",
    ]


def test_log_entry():
    """A log entry shows its timestamp, its level in its color and its message escaped."""
    entry = LogEntry(timestamp=NOW, level="warn", message="bucket [logs] is full")

    assert format_log_entry(entry) == "2026-01-05T09:30:00+00:00 [yellow]warn[/yellow] bucket \\[logs] is full"


def test_apply_again_command():
    """The apply-again command repeats the arguments, quoted for a shell."""
    assert (
        build_apply_again_command(["resources", "apply", "my bucket.yaml"]) == "pragma resources apply 'my bucket.yaml'"
    )


def test_unreadable_error_body():
    """An error body that is not JSON has no details."""
    assert build_resource_error_details(httpx.Response(409, content=b"<html>conflict</html>")) == []


def test_error_body_without_detail_object():
    """An error body without an object detail has no details."""
    bodies = ({"detail": "conflict"}, ["conflict"])

    assert [build_resource_error_details(build_error_response(body)) for body in bodies] == [[], []]


def test_error_details():
    """An object detail lists the missing dependencies, the reference, the states and the resource it names."""
    detail = {
        "missing_dependencies": ["acme/aws/role/writer"],
        "field": "arn",
        "reference_provider": "acme/aws",
        "reference_resource": "role",
        "reference_name": "writer",
        "current_state": "deleting",
        "resource_id": "acme/aws/bucket/logs",
    }
    responses = (build_error_response({"detail": detail}), build_error_response({"detail": {"field": "arn"}}))

    assert [build_resource_error_details(response) for response in responses] == [
        [
            "  Missing dependencies:",
            "    - acme/aws/role/writer",
            "  Reference: acme/aws/role/writer#arn",
            "  Current state: deleting",
            "  Target state: unknown",
            "  Resource: acme/aws/bucket/logs",
        ],
        [],
    ]
