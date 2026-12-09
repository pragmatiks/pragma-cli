"""Unit tests of how organization statuses are shown and what a deletion wait decides from each poll."""

import httpx
from pragma_sdk import OrganizationStatus
from pragma_sdk.models.api import OrganizationStatusResponse

from pragma_cli.commands.organizations import (
    format_status,
    is_deletion_finished,
    is_poll_missed,
    is_unauthenticated_refusal,
)


DELETING = OrganizationStatusResponse(status=OrganizationStatus.DELETING, slug="acme")
"""A poll reading the organization still being deleted."""

DELETED = OrganizationStatusResponse(status=OrganizationStatus.DELETED, slug="acme")
"""A poll reading the organization deleted."""


def build_refusal(status_code: int) -> httpx.HTTPStatusError:
    """Build the error a status poll the API refused raises.

    Args:
        status_code: The HTTP status the API answered.

    Returns:
        The refusal.
    """
    request = httpx.Request("GET", "https://api.example.com/organizations/current/status")

    return httpx.HTTPStatusError("refused", request=request, response=httpx.Response(status_code, request=request))


def test_status_colors():
    """Each status shows in its color, whatever its case, and an unknown one in white."""
    assert [format_status(status) for status in ("ready", "BOOTSTRAP_FAILED", "archived")] == [
        "[green]ready[/green]",
        "[red]BOOTSTRAP_FAILED[/red]",
        "[white]archived[/white]",
    ]


def test_unanswered_poll_is_missed():
    """A poll the API did not answer is missed, so the wait polls again."""
    assert is_poll_missed(httpx.ReadTimeout("timed out")) is True


def test_answered_poll_is_missed_on_server_error():
    """An answered poll is missed only for a server error."""
    assert [is_poll_missed(poll) for poll in (build_refusal(503), build_refusal(404), DELETING)] == [True, False, False]


def test_unauthenticated_refusal():
    """Only a 401 refusal is unauthenticated."""
    assert [is_unauthenticated_refusal(poll) for poll in (build_refusal(401), build_refusal(403), DELETING)] == [
        True,
        False,
        False,
    ]


def test_deletion_finished():
    """Only a poll reading the organization deleted finishes the wait."""
    assert [is_deletion_finished(poll) for poll in (DELETED, DELETING, build_refusal(404))] == [True, False, False]
