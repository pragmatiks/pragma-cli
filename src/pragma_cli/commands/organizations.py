"""Organization management commands.

Customer-realm self-scoped commands for the caller's own organization.
Cross-tenant administration (listing every organization, reading
another tenant's record) lives under the console realm and is exposed
by the separate ``pragma-console`` CLI; those endpoints are
deliberately not reachable from this CLI.
"""

from __future__ import annotations

import sys
import time
from typing import Annotated

import httpx
import typer
from pragma_sdk import Blocker, OrganizationStatus, PragmaClient
from pragma_sdk.models.api import MemberRole, Organization, OrganizationMember, OrganizationStatusResponse
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from pragma_cli import get_client
from pragma_cli.commands.auth import is_token_expired
from pragma_cli.commands.provider_output import fetch_with_spinner, print_blocker_commands
from pragma_cli.credentials import extract_client_token
from pragma_cli.errors import error_console, report_input_error, require_auth
from pragma_cli.exit_codes import FAILURE_EXIT_CODE, INPUT_ERROR_EXIT_CODE
from pragma_cli.helpers import OutputFormat, format_optional_value, output_data
from pragma_cli.teardown import POLL_INTERVAL_SECONDS


app = typer.Typer(help="Organization management commands")
members_app = typer.Typer(help="Organization member commands")
app.add_typer(members_app, name="members")

console = Console()

LEFT_ORGANIZATION_MESSAGE = (
    "[green]✓[/green] You left the organization. Run pragma auth login to choose another organization."
)
"""Success line printed after the caller's own membership is deleted."""

ORGANIZATION_STATUS_COLORS: dict[str, str] = {
    "ready": "green",
    "bootstrapping": "yellow",
    "deleting": "yellow",
    "bootstrap_failed": "red",
    "deleted": "red",
}
"""Rich colour for each organization status."""

PLATFORM_TEARDOWN_LINE = "Deleting {slug}. Waiting on platform teardown. Contact support if this does not finish."
"""Line printed while the organization is being deleted and no resource blocks the deletion."""

DELETED_STATUS_LINE = "Organization {slug} has been deleted."
"""Line ``organizations status`` prints under the ``deleted`` status, as does ``organizations delete``."""

DELETION_IMPACT_LINE = (
    "This permanently deletes {slug}, every project, every resource and every provider installation. "
    "It cannot be undone."
)
"""Line ``organizations delete`` prints before it asks for the organization's slug."""

SLUG_CONFIRMATION_PROMPT = "Type the organization slug to confirm"
"""Prompt ``organizations delete`` reads the organization's slug from."""

SLUG_MISMATCH_MESSAGE = "The confirmation does not match the organization slug. Type {slug} to confirm."
"""Error printed when the typed slug is not the organization's slug, matching the API's refusal."""

NOT_DELETABLE_MESSAGE = "Your organization is still being set up. Delete it once setup has finished or failed."
"""Error printed when the organization has no record yet or is still being set up, matching the API's refusal."""

DELETION_RUNNING_LINE = "Your organization is being deleted. Deletion cannot be cancelled."
"""Line printed when the organization's deletion already runs, matching the API's refusal."""

NOT_TERMINAL_MESSAGE = (
    "Without --slug the organization slug is typed at a prompt, but stdin is not a terminal. "
    "Pass --slug {slug} to confirm."
)
"""Input error printed when ``organizations delete`` has no ``--slug`` and stdin is not a terminal."""

DELETION_STARTED_LINE = "Deleting {slug}."
"""Line printed once Pragmatiks accepts the deletion."""

DELETION_FINISHED_LINE = "Organization {slug} deleted."
"""Line printed once the wait sees the organization deleted."""

DELETION_SESSION_EXPIRED_MESSAGE = (
    "Your session expired while waiting for the deletion. "
    "Run 'pragma auth login', then 'pragma organizations status' to see whether {slug} is deleted."
)
"""Error printed when a deletion poll is refused as unauthenticated because the stored session token expired."""


def format_status(status: str) -> str:
    """Wrap a lifecycle status string in Rich colour markup.

    Args:
        status: Lifecycle status returned by the API.

    Returns:
        Status string wrapped in Rich color markup.
    """
    color = ORGANIZATION_STATUS_COLORS.get(status.lower(), "white")
    return f"[{color}]{escape(status)}[/{color}]"


def print_organization_panel(organization: Organization) -> None:
    """Render the caller's organization as a labelled key/value list.

    Args:
        organization: The fetched organization record.
    """
    console.print()
    console.print("[bold]Organization[/bold]")
    console.print()
    console.print(f"  ID:      [cyan]{escape(organization.organization_id)}[/cyan]")
    console.print(f"  Name:    [cyan]{escape(organization.name)}[/cyan]")
    console.print(f"  Slug:    [cyan]{escape(organization.slug)}[/cyan]")
    console.print(f"  Status:  {format_status(organization.status.value)}")
    console.print(f"  Created: [dim]{organization.created_at.isoformat()}[/dim]")
    console.print(f"  Updated: [dim]{organization.updated_at.isoformat()}[/dim]")


@app.command("me")
def show_me(
    output: Annotated[
        OutputFormat,
        typer.Option("--output", "-o", help="Output format"),
    ] = OutputFormat.TABLE,
) -> None:
    """Show the caller's own organization.

    Calls ``GET /organizations/me`` and renders the result. Replaces
    the previous cross-tenant listing commands, which moved to the
    console realm.

    Examples:
        pragma organizations me
        pragma organizations me -o json
    """
    client = get_client()
    require_auth(client)

    organization = client.get_current_organization()

    if output == OutputFormat.TABLE:
        print_organization_panel(organization)
        return

    output_data(organization.model_dump(mode="json"), output)


def print_organization_status(organization_status: OrganizationStatusResponse) -> None:
    """Render the organization status, its bootstrap error and, while it is deleting, what the deletion waits for.

    Args:
        organization_status: The organization's stored status, slug,
            bootstrap error and blockers; the API answers a slug in every
            status but ``bootstrapping`` before the organization's record
            exists, a bootstrap error only under ``bootstrap_failed``, and
            blockers only under ``deleting``.
    """
    console.print()
    console.print("[bold]Organization Status[/bold]")
    console.print()
    console.print(f"  Status: {format_status(organization_status.status.value)}")

    if organization_status.bootstrap_error is not None:
        console.print(f"  Error:  [red]{escape(organization_status.bootstrap_error)}[/red]")
        console.print("  Try again from the Pragmatiks dashboard.")

    if organization_status.slug is None:
        return

    if organization_status.status == OrganizationStatus.DELETING:
        console.print()
        print_deletion_progress(organization_status.slug, organization_status.blockers)
        return

    if organization_status.status == OrganizationStatus.DELETED:
        console.print()
        console.print(DELETED_STATUS_LINE.format(slug=escape(organization_status.slug)))


def print_deletion_progress(slug: str, blockers: list[Blocker]) -> None:
    """Print what an organization's deletion waits for.

    Prints ``<slug> is waiting on:``, then each blocker as its project, its
    resource and its reason on one line, followed by the commands
    :func:`print_blocker_commands` prints; with no blocker, the
    platform-teardown line naming the slug.

    Args:
        slug: The organization's slug.
        blockers: Resources the deletion waits for.
    """
    if not blockers:
        console.print(PLATFORM_TEARDOWN_LINE.format(slug=escape(slug)))
        return

    console.print(f"[bold]{escape(slug)} is waiting on:[/bold]")
    for blocker in blockers:
        console.print(f"  {escape(blocker.project)}  {escape(blocker.resource)} — {escape(blocker.reason)}")
        print_blocker_commands(blocker.model_dump())


@app.command("status")
def show_status(
    output: Annotated[
        OutputFormat,
        typer.Option("--output", "-o", help="Output format"),
    ] = OutputFormat.TABLE,
) -> None:
    """Show the status of the caller's own organization.

    Prints the stored status: bootstrapping, ready, bootstrap_failed,
    deleting or deleted. Under bootstrap_failed, an Error row under the
    status gives why setting up the organization failed. While the
    organization is being deleted, the resources its deletion waits for
    follow with the commands that retry or abandon each, or, with none, a
    line saying it waits on platform teardown; once it is deleted, a line
    says so. JSON and YAML output carry the status, the slug, the bootstrap
    error and the blockers.
    Polling is safe in every status, and the command succeeds in every
    status.

    Examples:
        pragma organizations status
        pragma organizations status -o json
    """
    client = get_client()
    require_auth(client)

    organization_status = client.get_current_organization_status()

    if output == OutputFormat.TABLE:
        print_organization_status(organization_status)
        return

    output_data(organization_status.model_dump(mode="json"), output)


DeletionPoll = OrganizationStatusResponse | httpx.HTTPStatusError | httpx.TransportError
"""What one status poll during the deletion wait read: the status, a refusal, or no answer."""


def is_poll_missed(poll: DeletionPoll) -> bool:
    """Tell whether a status poll got no usable answer, so the wait polls again.

    Args:
        poll: The status the poll read, or the error it raised.

    Returns:
        ``True`` when the API could not be reached or answered with a
        server error.
    """
    if isinstance(poll, httpx.TransportError):
        return True

    return isinstance(poll, httpx.HTTPStatusError) and poll.response.is_server_error


def is_unauthenticated_refusal(poll: DeletionPoll) -> bool:
    """Tell whether a status poll was refused as unauthenticated (401).

    Args:
        poll: The status the poll read, or the error it raised.

    Returns:
        ``True`` for a 401 refusal.
    """
    return isinstance(poll, httpx.HTTPStatusError) and poll.response.status_code == httpx.codes.UNAUTHORIZED


def is_deletion_finished(poll: DeletionPoll) -> bool:
    """Tell whether a status poll shows the organization deleted.

    Args:
        poll: The status the poll read, or the error it raised.

    Returns:
        ``True`` for a ``deleted`` status.
    """
    return isinstance(poll, OrganizationStatusResponse) and poll.status == OrganizationStatus.DELETED


def read_deletion_poll(client: PragmaClient) -> DeletionPoll:
    """Read the organization's status, returning a refusal or a transport error instead of raising it.

    Args:
        client: Authenticated API client.

    Returns:
        The organization's status, or the error the read raised.
    """
    try:
        return client.get_current_organization_status()
    except (httpx.HTTPStatusError, httpx.TransportError) as error:
        return error


def wait_organization_deleted(client: PragmaClient, slug: str) -> None:
    """Poll the organization's status until it is deleted, printing what the deletion waits for.

    Polls every ``POLL_INTERVAL_SECONDS`` with no time limit, and prints the
    blockers again only when they change. A poll that cannot reach the API
    or gets a server error is skipped. The organization is deleted from the
    identity provider before it is stamped ``deleted``, so the caller's
    credentials may stop working first: a poll refused as unauthenticated
    settles the wait, unless the client's token has expired, which explains
    the refusal on its own (the CLI never refreshes the stored session token).

    Args:
        client: Authenticated API client.
        slug: The organization's slug.

    Raises:
        typer.Exit: With ``FAILURE_EXIT_CODE`` if a poll is refused as
            unauthenticated after the client's token expired.
        httpx.HTTPStatusError: If a poll is refused with a client error
            other than as unauthenticated.
    """  # noqa: DOC502
    token = extract_client_token(client) or ""
    shown: list[Blocker] | None = None

    while True:
        poll = read_deletion_poll(client)

        if is_poll_missed(poll):
            time.sleep(POLL_INTERVAL_SECONDS)
            continue

        if is_unauthenticated_refusal(poll) and is_token_expired(token):
            error_console.print(f"[red]Error:[/red] {escape(DELETION_SESSION_EXPIRED_MESSAGE.format(slug=slug))}")
            raise typer.Exit(FAILURE_EXIT_CODE)

        if is_unauthenticated_refusal(poll) or is_deletion_finished(poll):
            console.print(DELETION_FINISHED_LINE.format(slug=escape(slug)))
            return

        if not isinstance(poll, OrganizationStatusResponse):
            raise poll

        if poll.blockers != shown:
            print_deletion_progress(slug, poll.blockers)
            shown = poll.blockers

        time.sleep(POLL_INTERVAL_SECONDS)


def start_deletion(client: PragmaClient, organization_slug: str, slug: str | None) -> None:
    """Confirm the organization's slug, then ask Pragmatiks to delete the organization.

    Prints the impact line on stderr, then takes the confirmation from
    ``slug`` or, at a terminal, from the prompt.

    Args:
        client: Authenticated API client.
        organization_slug: The organization's slug.
        slug: The slug passed with ``--slug``, or ``None`` to prompt for it.

    Raises:
        typer.Exit: With ``INPUT_ERROR_EXIT_CODE`` if there is no ``--slug``
            and stdin is not a terminal, or the confirmation does not match.
    """  # noqa: DOC502
    if slug is None and not sys.stdin.isatty():
        report_input_error(ValueError(NOT_TERMINAL_MESSAGE.format(slug=organization_slug)))

    error_console.print(DELETION_IMPACT_LINE.format(slug=escape(organization_slug)))
    confirmation = slug if slug is not None else typer.prompt(SLUG_CONFIRMATION_PROMPT, err=True)

    if confirmation != organization_slug:
        error_console.print(f"[red]Error:[/red] {escape(SLUG_MISMATCH_MESSAGE.format(slug=organization_slug))}")
        raise typer.Exit(INPUT_ERROR_EXIT_CODE)

    client.delete_organization(confirmation)
    error_console.print()
    console.print(DELETION_STARTED_LINE.format(slug=escape(organization_slug)))


@app.command("delete")
def delete_organization(
    slug: Annotated[
        str | None,
        typer.Option("--slug", help="Organization slug confirming the deletion, instead of the prompt"),
    ] = None,
    no_wait: Annotated[
        bool,
        typer.Option("--no-wait", help="Return as soon as Pragmatiks accepts the deletion"),
    ] = False,
) -> None:
    """Delete your organization, with every project, resource and provider installation in it.

    Only an organization admin can delete it, and deletion cannot be
    cancelled. Asks for the organization's slug, or takes it from
    ``--slug``, which is required when stdin is not a terminal; a slug that
    does not match sends nothing. Then waits until the organization is
    deleted, printing the resources the deletion waits for and the commands
    that retry or abandon each, unless ``--no-wait`` is passed. An
    organization already being deleted is waited on without asking, and an
    organization already deleted is reported as such.

    Examples:
        pragma organizations delete
        pragma organizations delete --slug acme-labs --no-wait

    \f

    Args:
        slug: The organization's slug, skipping the prompt.
        no_wait: Return once the deletion is accepted.

    Raises:
        typer.Exit: If the organization is still being set up, or the slug
            is missing without a terminal or does not match.
    """
    client = get_client()
    require_auth(client)

    organization_status = client.get_current_organization_status()
    organization_slug = organization_status.slug

    if organization_slug is None or organization_status.status == OrganizationStatus.BOOTSTRAPPING:
        error_console.print(f"[red]Error:[/red] {NOT_DELETABLE_MESSAGE}")
        raise typer.Exit(FAILURE_EXIT_CODE)

    if organization_status.status == OrganizationStatus.DELETED:
        console.print(DELETED_STATUS_LINE.format(slug=escape(organization_slug)))
        return

    if organization_status.status == OrganizationStatus.DELETING:
        console.print(DELETION_RUNNING_LINE)
    else:
        start_deletion(client, organization_slug, slug)

    if no_wait:
        return

    wait_organization_deleted(client, organization_slug)


def print_members_table(members: list[OrganizationMember]) -> None:
    """Print organization members as a table with User ID, Identifier and Role columns.

    Args:
        members: Members of the caller's organization.
    """
    table = Table(show_header=True, header_style="bold")
    table.add_column("User ID")
    table.add_column("Identifier")
    table.add_column("Role")

    for member in members:
        table.add_row(escape(member.user_id), format_optional_value(member.identifier), member.role.value)

    console.print(table)


@members_app.command("list")
def list_members(
    output: Annotated[
        OutputFormat,
        typer.Option("--output", "-o", help="Output format"),
    ] = OutputFormat.TABLE,
) -> None:
    """List the members of your organization.

    Examples:
        pragma organizations members list
        pragma organizations members list -o json
    """
    client = get_client()
    require_auth(client)

    members = fetch_with_spinner("Fetching members...", client.list_organization_members)

    if output != OutputFormat.TABLE:
        output_data([member.model_dump(mode="json") for member in members], output)
        return

    if not members:
        console.print("[dim]No members found.[/dim]")
        return

    print_members_table(members)


@members_app.command("update")
def update_member(
    user_id: Annotated[str, typer.Argument(help="User ID of the member")],
    role: Annotated[MemberRole, typer.Option("--role", help="New role of the member")],
) -> None:
    """Update a member's role. Only an organization admin can update roles.

    Examples:
        pragma organizations members update user_123 --role admin
    """
    client = get_client()
    require_auth(client)

    member = fetch_with_spinner("Updating member...", lambda: client.update_organization_member_role(user_id, role))

    console.print(f"[green]✓[/green] Updated {escape(member.user_id)}: {member.role.value}")


def delete_membership(client: PragmaClient, user_id: str, caller_user_id: str, prompt: str, yes: bool) -> None:
    """Confirm, then delete a membership and print the outcome.

    Shared by ``members delete`` and ``members leave``: deleting the caller's own membership prints
    the left-organization message, any other the deleted-membership line.

    Args:
        client: Authenticated API client.
        user_id: User ID of the member whose membership is deleted.
        caller_user_id: User ID of the signed-in caller.
        prompt: Confirmation question asked unless ``yes``.
        yes: Skip the confirmation prompt.

    Raises:
        typer.Exit: When the confirmation is declined.
    """
    if not yes and not typer.confirm(prompt):
        error_console.print("[dim]Cancelled.[/dim]")
        raise typer.Exit()

    fetch_with_spinner("Deleting membership...", lambda: client.delete_organization_member(user_id))

    if user_id == caller_user_id:
        console.print(LEFT_ORGANIZATION_MESSAGE)
        return

    console.print(f"[green]✓[/green] Deleted the membership of {escape(user_id)}.")


@members_app.command("delete")
def delete_member(
    user_id: Annotated[str, typer.Argument(help="User ID of the member")],
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Skip confirmation prompt")] = False,
) -> None:
    """Delete a member's membership. Deleting your own membership leaves the organization.

    Run ``pragma auth whoami`` to see your own user ID, or ``pragma organizations members leave``
    to leave without it.

    Examples:
        pragma organizations members delete user_123
        pragma organizations members delete user_123 --yes

    \f

    Args:
        user_id: User ID of the member whose membership is deleted.
        yes: Skip the confirmation prompt.
    """
    client = get_client()
    require_auth(client)

    caller_user_id = fetch_with_spinner("Fetching your account...", client.get_me).user_id

    delete_membership(client, user_id, caller_user_id, f"Delete the membership of {user_id}?", yes)


@members_app.command("leave")
def leave_organization(
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Skip confirmation prompt")] = False,
) -> None:
    """Leave the organization by deleting your own membership.

    Examples:
        pragma organizations members leave
        pragma organizations members leave --yes

    \f

    Args:
        yes: Skip the confirmation prompt.
    """
    client = get_client()
    require_auth(client)

    user_id = fetch_with_spinner("Fetching your account...", client.get_me).user_id

    delete_membership(client, user_id, user_id, "Leave the organization?", yes)
