"""Project management commands."""

from __future__ import annotations

from typing import Annotated

import click
import typer
from pragma_sdk import (
    CreateProjectRequest,
    DeleteProjectRequest,
    PragmaClient,
    Project,
    ResourceFailedError,
    TeardownImpact,
    UpdateProjectRequest,
)
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from pragma_cli import get_client
from pragma_cli.commands.provider_output import print_blocker_entries
from pragma_cli.config import ContextConfig, load_config, select_context, update_config
from pragma_cli.errors import error_console
from pragma_cli.exit_codes import FAILURE_EXIT_CODE, INPUT_ERROR_EXIT_CODE
from pragma_cli.helpers import OutputFormat, output_data
from pragma_cli.project_context import (
    extract_context_name,
    format_effective_project,
    print_project_override_warning,
    resolve_effective_project,
)
from pragma_cli.teardown import (
    DEFAULT_WAIT_TIMEOUT_SECONDS,
    DRY_RUN_HELP,
    WAIT_HELP,
    WAIT_TIMEOUT_HELP,
    ProjectDeletionBlockedError,
    TeardownBlockedError,
    print_impact,
    report_teardown_blocked,
    watch_project_deletion,
)


app = typer.Typer(help="Project management commands")

console = Console()

PROJECT_DELETION_STARTED = "Deleting project {} — every resource in it and the project are deleted when this completes."


def print_projects_table(projects: list[dict]) -> None:
    """Render projects in a table.

    Args:
        projects: Project payloads to display.
    """
    table = Table(show_header=True, header_style="bold")
    table.add_column("ID")
    table.add_column("Name")
    table.add_column("Organization ID")
    table.add_column("State")
    table.add_column("Updated")

    for project in projects:
        table.add_row(
            escape(project["project_id"]),
            escape(project["name"]),
            escape(project["organization_id"]),
            escape(project["lifecycle_state"]),
            escape(project["updated_at"]),
        )

    console.print(table)


def print_project_detail(projects: list[dict]) -> None:
    """Render a single project as key-value rows.

    A deleting project then prints ``<name> is waiting on:`` and the
    resources its deletion waits for, as :func:`print_blocker_entries` words
    them.

    Args:
        projects: Single-item list containing the target project.
    """
    project = projects[0]

    table = Table(show_header=False, box=None)
    table.add_column("Field", style="bold")
    table.add_column("Value")

    table.add_row("ID", escape(project["project_id"]))
    table.add_row("Name", escape(project["name"]))
    table.add_row("Organization ID", escape(project["organization_id"]))
    table.add_row("State", escape(project["lifecycle_state"]))
    table.add_row("Created", escape(project["created_at"]))
    table.add_row("Updated", escape(project["updated_at"]))

    console.print(table)

    if project.get("blockers"):
        console.print()
        console.print(f"[bold]{escape(project['name'])} is waiting on:[/bold]")
        print_blocker_entries(project["blockers"])


def project_payload(project: Project) -> dict:
    """Convert a project model to JSON-safe CLI output data.

    Args:
        project: Project model from the SDK.

    Returns:
        JSON-serializable project payload.
    """
    return project.model_dump(mode="json")


def active_context_name(ctx: typer.Context) -> str:
    """Return the resolved context name for the active CLI invocation.

    Honors the global ``--context``/``-c`` flag by reading the value the
    root callback stored on ``ctx.obj``. Falls back to the persistent
    current context when the root callback has not run (e.g. completion).

    Args:
        ctx: Active Typer context for the invoked command.

    Returns:
        Context name to operate on.
    """
    return extract_context_name(ctx) or load_config().current_context


def current_context_config(ctx: typer.Context) -> tuple[str, ContextConfig]:
    """Return the active context and its config object.

    Args:
        ctx: Active Typer context used to resolve the target context name.

    Returns:
        Tuple of context name and mutable context config.

    Raises:
        UnknownContextError: If the context is not in the configuration.
    """  # noqa: DOC502
    context_name = active_context_name(ctx)
    return context_name, select_context(load_config(), context_name)


@app.command("list")
def list_projects(
    output: Annotated[OutputFormat, typer.Option("--output", "-o", help="Output format")] = OutputFormat.TABLE,
) -> None:
    """List projects visible to the current caller."""
    projects = get_client().list_projects()

    if not projects and output == OutputFormat.TABLE:
        console.print("[dim]No projects found.[/dim]")
        return

    output_data([project_payload(project) for project in projects], output, table_renderer=print_projects_table)


@app.command("get")
def get_project(
    project_id: Annotated[str, typer.Argument(help="Project ID")],
    output: Annotated[OutputFormat, typer.Option("--output", "-o", help="Output format")] = OutputFormat.TABLE,
) -> None:
    """Get a project by ID."""
    project = get_client().get_project(project_id)
    output_data([project_payload(project)], output, table_renderer=print_project_detail)


@app.command("create")
def create_project(
    name: Annotated[str, typer.Argument(help="Human-readable project name")],
) -> None:
    """Create a project."""
    project = get_client().create_project(CreateProjectRequest(name=name))
    console.print(f"[green]Created project:[/green] {escape(project.name)} ({escape(project.project_id)})")


@app.command("update")
def update_project(
    project_id: Annotated[str, typer.Argument(help="Project ID")],
    name: Annotated[str, typer.Option("--name", help="Human-readable project name")],
) -> None:
    """Update project metadata."""
    project = get_client().update_project(project_id, UpdateProjectRequest(name=name))
    console.print(f"[green]Updated project:[/green] {escape(project.name)} ({escape(project.project_id)})")


def check_confirmation_flags(yes: bool, confirm: str | None) -> None:
    """Check that ``--yes`` and ``--confirm`` are given together or not at all.

    Args:
        yes: Whether the caller passed ``--yes`` to skip interactive confirmation.
        confirm: Value passed via ``--confirm``, required when ``yes`` is set.

    Raises:
        click.UsageError: If only one of ``--yes`` and ``--confirm`` is given.
    """
    if yes and confirm is None:
        raise click.UsageError("--confirm <name> is required with --yes.")

    if not yes and confirm is not None:
        raise click.UsageError("--confirm can only be used together with --yes.")


def wait_project_deleted(client: PragmaClient, project: Project, impact: list[TeardownImpact], timeout: float) -> None:
    """Block until a deleting project is gone, reporting each resource as it goes.

    Args:
        client: SDK client.
        project: The project the deletion was accepted for.
        impact: Impact rows returned by the deletion.
        timeout: Seconds to wait before giving up; ``0`` waits forever.

    Raises:
        typer.Exit: With ``FAILURE_EXIT_CODE`` if a resource fails to tear
            down, a teardown is blocked by one, or the project is not gone
            in time.
    """
    name = escape(project.name)
    project_flag = f"pragma --project {escape(project.project_id)}"

    try:
        watch_project_deletion(client, project.project_id, impact, timeout=timeout)
    except TeardownBlockedError as e:
        report_teardown_blocked(e)
    except ProjectDeletionBlockedError as e:
        error_console.print(f"[red]{name} is waiting on:[/red]")
        print_blocker_entries([blocker.model_dump() for blocker in e.blockers], destination=error_console)
        raise typer.Exit(FAILURE_EXIT_CODE) from e
    except ResourceFailedError as e:
        error_console.print(
            f"[red]Error deleting project {name}:[/red] {escape(str(e.error or e))}. "
            f"Run 'pragma projects get {escape(project.project_id)}' to see what the deletion waits for "
            "and the commands that retry or abandon it."
        )
        raise typer.Exit(FAILURE_EXIT_CODE) from e
    except TimeoutError as e:
        error_console.print(
            f"[red]Error deleting project {name}:[/red] Deletion is still running after {timeout}s. "
            f"Run '{project_flag} resources list' to see what is left."
        )
        raise typer.Exit(FAILURE_EXIT_CODE) from e

    console.print(f"Deleted project {name}")


@app.command("delete")
def delete_project(
    project_id: Annotated[str, typer.Argument(help="Project ID")],
    yes: Annotated[bool, typer.Option("--yes", help="Skip the interactive confirmation prompt")] = False,
    confirm: Annotated[str | None, typer.Option("--confirm", help="Typed confirmation value")] = None,
    wait: Annotated[bool, typer.Option("--wait", help=WAIT_HELP)] = False,
    wait_timeout: Annotated[
        float, typer.Option("--wait-timeout", min=0, help=WAIT_TIMEOUT_HELP)
    ] = DEFAULT_WAIT_TIMEOUT_SECONDS,
    dry_run: Annotated[bool, typer.Option("--dry-run", help=DRY_RUN_HELP)] = False,
) -> None:
    """Delete a project and every resource in it, after typed confirmation of its name.

    Prints the resources the deletion reaches first; without ``--yes`` the
    prompt follows that list. Every resource is deleted, tearing down what
    is provisioned, and the project is removed once the last one is. The
    command returns as soon as Pragmatiks accepts the request unless
    ``--wait`` is passed. ``--dry-run`` prints the list, asks for no
    confirmation and changes nothing.

    Usage:
        pragma projects delete <project_id>
        pragma projects delete --yes --confirm <name> --wait <project_id>
        pragma projects delete --dry-run <project_id>

    \f

    Raises:
        typer.Exit: If confirmation does not match, or with ``--wait`` if the
            deletion fails or does not finish in time.
        click.UsageError: If ``--yes`` and ``--confirm`` are combined incorrectly.
    """  # noqa: DOC502
    if not dry_run:
        check_confirmation_flags(yes, confirm)

    client = get_client()
    project = client.delete_project(project_id, dry_run=True)

    if dry_run:
        console.print(f"Dry run — project {escape(project.name)} was not deleted.")
        print_impact(project.impact)
        return

    print_impact(project.impact)

    confirmation = confirm if confirm is not None else typer.prompt("Type the project name to confirm deletion")

    if confirmation != project.name:
        error_console.print(
            f"[red]Error:[/red] Confirmation did not match the project name '{escape(project.name)}'. "
            "Type the name exactly, or pass --yes --confirm <name>."
        )
        raise typer.Exit(INPUT_ERROR_EXIT_CODE)

    response = client.delete_project(project_id, DeleteProjectRequest(confirmation=confirmation))
    console.print(PROJECT_DELETION_STARTED.format(escape(project.name)))

    if wait:
        wait_project_deleted(client, project, response.impact, wait_timeout)


@app.command("use")
def use_project(
    ctx: typer.Context,
    project_id: Annotated[str, typer.Argument(help="Project ID")],
) -> None:
    """Persist the default project on the current CLI context.

    Honors the global ``--context``/``-c`` flag so that
    ``pragma -c staging projects use <project-id>`` writes to the staging
    context instead of the persistent current context.

    \f

    Raises:
        UnknownContextError: If the active context is not in the configuration.
    """  # noqa: DOC502
    context_name = active_context_name(ctx)

    with update_config() as config:
        select_context(config, context_name).project = project_id

    console.print(f"[green]Current project for context '{escape(context_name)}':[/green] {escape(project_id)}")


@app.command("current")
def current_project(
    ctx: typer.Context,
    output: Annotated[OutputFormat, typer.Option("--output", "-o", help="Output format")] = OutputFormat.TABLE,
) -> None:
    """Show the project commands target and its source for the active context.

    Honors the global ``--context``/``-c`` flag, the ``--project`` flag and
    ``PRAGMA_PROJECT``, and warns on stderr when the effective project
    differs from the context default.

    \f

    Raises:
        UnknownContextError: If the context is not in the configuration.
    """  # noqa: DOC502
    context_name, context_config = current_context_config(ctx)
    effective = resolve_effective_project(ctx)

    payload = {
        "project": effective.project if effective is not None else None,
        "source": str(effective.source) if effective is not None else None,
    }
    output_data(
        payload,
        output,
        table_renderer=lambda _: console.print(
            escape(format_effective_project(effective)), highlight=False, soft_wrap=True
        ),
    )

    print_project_override_warning(context_name, context_config.project, effective)
