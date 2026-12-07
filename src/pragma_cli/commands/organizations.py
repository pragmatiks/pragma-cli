"""Organization management commands.

Customer-realm self-scoped commands for the caller's own organization.
Cross-tenant administration (listing every organization, reading
another tenant's record) lives under the console realm and is exposed
by the separate ``pragma-console`` CLI; those endpoints are
deliberately not reachable from this CLI.
"""

from __future__ import annotations

from typing import Annotated

import typer
from pragma_sdk import PragmaClient
from pragma_sdk.models.api import MemberRole, Organization, OrganizationMember, OrganizationStatusResponse
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from pragma_cli import get_client
from pragma_cli.commands.provider_output import fetch_with_spinner
from pragma_cli.errors import error_console, require_auth
from pragma_cli.helpers import OutputFormat, format_optional_value, output_data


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

DELETION_STATUS_LINES: dict[str, str] = {
    "deleting": "Deleting {slug}. Waiting on platform teardown. Contact support if this does not finish.",
    "deleted": "Organization {slug} has been deleted.",
}
"""Line printed under the ``deleting`` and ``deleted`` statuses, naming the organization's slug."""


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
    """Render the organization status, with its bootstrap error and its deletion line.

    Args:
        organization_status: The organization's stored status, slug and
            bootstrap error; the API answers a slug in every status but
            ``bootstrapping`` before the organization's record exists, and a
            bootstrap error only under ``bootstrap_failed``.
    """
    console.print()
    console.print("[bold]Organization Status[/bold]")
    console.print()
    console.print(f"  Status: {format_status(organization_status.status.value)}")

    if organization_status.bootstrap_error is not None:
        console.print(f"  Error:  [red]{escape(organization_status.bootstrap_error)}[/red]")
        console.print("  Try again from the Pragmatiks dashboard.")

    deletion_line = DELETION_STATUS_LINES.get(organization_status.status.value)

    if deletion_line is None or organization_status.slug is None:
        return

    console.print()
    console.print(deletion_line.format(slug=escape(organization_status.slug)))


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
    organization is being deleted, and once it is deleted, a line under the
    status says so and names the organization's slug. JSON and YAML output
    carry the status, the slug and the bootstrap error.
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
