"""Teardown impact rendering and cascade progress for resource and project commands."""

from __future__ import annotations

import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import NoReturn

import httpx
import typer
from pragma_sdk import (
    Blocker,
    LifecycleState,
    PragmaClient,
    ProjectResources,
    ResourceFailedError,
    TeardownAction,
    TeardownImpact,
)
from rich.console import Console
from rich.markup import escape

from pragma_cli.errors import error_console
from pragma_cli.exit_codes import FAILURE_EXIT_CODE


console = Console()

POLL_INTERVAL_SECONDS = 2.0
DEFAULT_WAIT_TIMEOUT_SECONDS = 300.0

WAIT_HELP = "Wait for teardown to finish before returning."
WAIT_TIMEOUT_HELP = "Seconds to wait when --wait is passed; 0 waits forever."
DRY_RUN_HELP = "Preview the teardown and the resources it reaches without changing anything."

ACTION_WORDING = {
    TeardownAction.TEARDOWN: "torn down",
    TeardownAction.WALK_THROUGH: "left in draft",
    TeardownAction.DEPENDENT_WAITING: "moved to waiting until its dependency returns",
    TeardownAction.DEPENDENT_FAILED: "failed, its dependency is deleted",
    TeardownAction.ABANDON: "abandoned, its external object is left running",
}

DEACTIVATION_SETTLED_LABELS: Mapping[LifecycleState, str] = MappingProxyType({
    LifecycleState.DRAFT: "done",
    LifecycleState.DELETED: "deleted",
})
DELETION_SETTLED_LABELS: Mapping[LifecycleState, str] = MappingProxyType({LifecycleState.DELETED: "done"})


class TeardownBlockedError(Exception):
    """A resource a teardown reaches failed to tear down, so the resource that owns it cannot finish.

    Attributes:
        message: The owner's blocked message for the failed resource, as the
            API wrote it: which resource cannot finish, which one failed, and
            the commands that retry or abandon it.
        reason: The failed resource's own failure reason, or None when the
            API sent none.
    """

    def __init__(self, message: str, reason: str | None) -> None:
        """Record the blocked message and the failure reason.

        Args:
            message: The owner's blocked message for the failed resource.
            reason: The failed resource's failure reason.
        """
        super().__init__(message)
        self.message = message
        self.reason = reason


class ProjectDeletionBlockedError(Exception):
    """A project's deletion waits for a resource that is ``failed``, so it cannot finish.

    Attributes:
        name: The project's name.
        blockers: Every resource the deletion waits for, as the project's
            read returned them; at least one names a ``failed`` resource.
    """

    def __init__(self, name: str, blockers: list[Blocker]) -> None:
        """Record the project's name and what its deletion waits for.

        Args:
            name: The project's name.
            blockers: Every resource the deletion waits for.
        """
        super().__init__(f"project {name} cannot finish deleting")
        self.name = name
        self.blockers = blockers


@dataclass(frozen=True)
class TeardownOptions:
    """How a deactivate or delete command behaves.

    Attributes:
        wait: Block until the teardown finishes.
        wait_timeout: Seconds to wait before giving up; ``0`` waits forever.
        dry_run: Preview the teardown without changing anything.
    """

    wait: bool
    wait_timeout: float
    dry_run: bool


def print_impact(impact: list[TeardownImpact]) -> None:
    """Print one indented line per resource the teardown reaches.

    Each line names the resource, the state it is in before the teardown and
    what the teardown does to it: ``  <id> (<state>) — <action>``.

    Args:
        impact: Impact rows returned by a deactivate or delete call.
    """
    if not impact:
        return

    console.print("Resources this reaches:")
    for row in impact:
        console.print(f"  {row.id} ({row.lifecycle_state.value}) — {ACTION_WORDING[row.action]}")


def map_resources_by_id(resources: Iterable[dict]) -> dict[str, dict]:
    """Key listed resources by their identity.

    Args:
        resources: Resources as a poll listed them.

    Returns:
        The resources, each under its ``id``.
    """
    return {resource["id"]: resource for resource in resources}


def compute_observed_state(present: Mapping[str, dict], resource_id: str) -> LifecycleState:
    """Name the state a polled resource is in, counting one the poll did not list as deleted.

    Args:
        present: Resources the last poll listed, by identity.
        resource_id: Identity of the resource to look up.

    Returns:
        The resource's lifecycle state, or ``DELETED`` when the poll did not
        list it.
    """
    if resource_id not in present:
        return LifecycleState.DELETED
    return LifecycleState(present[resource_id]["lifecycle_state"])


def find_failed_resource_id(present: Mapping[str, dict], resource_ids: Iterable[str]) -> str | None:
    """Find the first resource, by identity, that the last poll lists as ``failed``.

    Args:
        present: Resources the last poll listed, by identity.
        resource_ids: Identities of the resources to check.

    Returns:
        The lowest identity among the resources listed as ``failed``, or None
        when none is.
    """
    for resource_id in sorted(resource_ids):
        if compute_observed_state(present, resource_id) == LifecycleState.FAILED:
            return resource_id

    return None


def compute_settled_states(
    present: Mapping[str, dict], resource_ids: Iterable[str], settled_labels: Mapping[LifecycleState, str]
) -> dict[str, LifecycleState]:
    """Pick the resources the last poll shows settled, with the state each settled in.

    A resource the poll did not list counts as deleted
    (:func:`compute_observed_state`).

    Args:
        present: Resources the last poll listed, by identity.
        resource_ids: Identities of the resources still tearing down.
        settled_labels: Each state a torn-down resource settles in.

    Returns:
        Each resource whose observed state is one of ``settled_labels``,
        under its identity, with that state.
    """
    observed = {resource_id: compute_observed_state(present, resource_id) for resource_id in resource_ids}
    return {resource_id: state for resource_id, state in observed.items() if state in settled_labels}


def has_failed_blocker(blockers: list[Blocker], present: Mapping[str, dict]) -> bool:
    """Tell whether a deletion waits for a resource that is ``failed``.

    A ``failed`` resource stays failed until someone retries or abandons it,
    so a wait for it never ends on its own; a blocker naming a resource that
    is still tearing down, waiting or gone does not count.

    Args:
        blockers: The resources the deletion waits for.
        present: Resources the last poll listed, by identity.

    Returns:
        True when any blocker names a listed resource that is ``failed``.
    """
    return find_failed_resource_id(present, [blocker.resource for blocker in blockers]) is not None


def format_owner_id(owner: Mapping[str, str]) -> str:
    """Format the owner a read names on a resource as its ``org/provider/resource/name`` identity.

    Args:
        owner: The ``owner`` the API returned on a resource.

    Returns:
        The owner's identity, the form a listed resource's ``id`` takes.
    """
    return f"{owner['provider']}/{owner['resource']}/{owner['name']}"


def find_blocked_message(present: Mapping[str, dict], failed: dict) -> str | None:
    """Find the blocked message the owner of a failed resource carries for it.

    Args:
        present: Resources the last poll listed, by identity.
        failed: The failed resource as the poll listed it.

    Returns:
        The ``blocked_message`` of the owner's blocker naming the failed
        resource, or None when the resource has no listed owner or the
        owner's blocker carries none.
    """
    owner = failed.get("owner")
    if not owner:
        return None

    owner_resource = present.get(format_owner_id(owner))
    if owner_resource is None:
        return None

    for blocker in owner_resource.get("blockers") or []:
        if blocker["resource"] == failed["id"] and blocker.get("blocked_message"):
            return blocker["blocked_message"]
    return None


def raise_teardown_failure(present: Mapping[str, dict], resource_id: str, requested_id: str | None) -> NoReturn:
    """Raise the error a watched teardown stops with for a resource that failed.

    A failed resource other than the requested one whose owner names it in a
    blocked message stops that owner from finishing, so the error carries the
    owner's message; any other failure is the resource's own.

    Args:
        present: Resources the last poll listed, by identity.
        resource_id: Identity of the failed resource.
        requested_id: Identity of the resource the command named, or None
            when the command named a project.

    Raises:
        TeardownBlockedError: For a failed resource blocking its owner.
        ResourceFailedError: For any other failed resource.
    """
    payload = present[resource_id]
    if resource_id != requested_id:
        blocked_message = find_blocked_message(present, payload)
        if blocked_message is not None:
            raise TeardownBlockedError(blocked_message, payload.get("error"))
    raise ResourceFailedError(resource_id=resource_id, error=payload.get("error"), resource_data=payload)


def watch_teardown(
    project: ProjectResources,
    impact: list[TeardownImpact],
    *,
    requested_id: str | None,
    timeout: float,
    settled_labels: Mapping[LifecycleState, str],
) -> LifecycleState | None:
    """Block until every resource a teardown tears down has settled, reporting each one.

    Every teardown leaves the rows it reaches in place: a deactivation returns
    them to draft, a deletion leaves them deleted until the archive claims
    them. A delete accepted while a resource is deactivating takes it over, so
    a deactivation also settles a resource that ends deleted
    (``DEACTIVATION_SETTLED_LABELS``). A resource that no longer resolves
    counts as deleted.

    Args:
        project: Project-scoped SDK handle.
        impact: Impact rows returned by the deactivate or delete call.
        requested_id: Identity of the resource the command named, in
            ``org/provider/resource/name`` form, or None when the command
            named a project.
        timeout: Seconds to wait before giving up; ``0`` waits forever.
        settled_labels: Each state a torn-down resource settles in, and the
            label its settled line is printed with.

    Returns:
        The state the requested resource settled in, or None when the
        teardown did not tear it down or the command named a project.

    Raises:
        TeardownBlockedError: If a resource the teardown reaches, other than
            the requested one, fails to tear down and its owner's blocker
            for it carries a blocked message.
        ResourceFailedError: If any other resource the teardown reaches fails.
        TimeoutError: If resources have not settled when ``timeout`` expires.
    """  # noqa: DOC502
    remaining = {row.id for row in impact if row.action == TeardownAction.TEARDOWN}
    requested_state: LifecycleState | None = None
    deadline = time.monotonic() + timeout if timeout else None

    while remaining:
        present = map_resources_by_id(project.list_resources())
        settled = compute_settled_states(present, remaining, settled_labels)

        for resource_id in sorted(settled):
            console.print(f"  [green]{settled_labels[settled[resource_id]]}[/green] {resource_id}")
        requested_state = settled.get(requested_id, requested_state)
        remaining -= settled.keys()

        failed_id = find_failed_resource_id(present, remaining)
        if failed_id is not None:
            raise_teardown_failure(present, failed_id, requested_id)

        if not remaining:
            break

        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError(f"{len(remaining)} resource(s) still tearing down after {timeout}s")

        time.sleep(POLL_INTERVAL_SECONDS)

    return requested_state


def watch_project_deletion(
    client: PragmaClient,
    project_id: str,
    impact: list[TeardownImpact],
    *,
    timeout: float,
) -> None:
    """Block until a deleting project is gone, reporting each resource its deletion tears down.

    Reports the resources as :func:`watch_teardown` does, then polls the
    project as :func:`poll_project_deletion` does. The project is removed
    once every resource in it is deleted, so a not-found answer at either
    stage means the deletion completed.

    Args:
        client: SDK client.
        project_id: Identifier of a project the caller saw ``deleting``.
        impact: Impact rows returned by the project deletion.
        timeout: Seconds to wait, across both stages, before giving up;
            ``0`` waits forever.

    Raises:
        TeardownBlockedError: If a resource fails to tear down and its
            owner's blocker for it carries a blocked message.
        ResourceFailedError: If any other resource the deletion reaches fails.
        ProjectDeletionBlockedError: If the project's deletion waits for a
            resource that is ``failed``.
        TimeoutError: If the project still exists when ``timeout`` expires.
        httpx.HTTPStatusError: If a poll fails other than with not found.
    """  # noqa: DOC502
    deadline = time.monotonic() + timeout if timeout else None

    try:
        watch_teardown(
            client.project(project_id),
            impact,
            requested_id=None,
            timeout=timeout,
            settled_labels=DELETION_SETTLED_LABELS,
        )
        poll_project_deletion(client, project_id, deadline=deadline, timeout=timeout)
    except httpx.HTTPStatusError as error:
        if error.response.status_code != httpx.codes.NOT_FOUND:
            raise


def poll_project_deletion(client: PragmaClient, project_id: str, *, deadline: float | None, timeout: float) -> NoReturn:
    """Poll a deleting project until a read of it fails.

    Each poll reads the project and, while its deletion waits for resources,
    lists the project's resources to tell whether one it waits for is
    ``failed`` (:func:`has_failed_blocker`). The project answers not found
    once its deletion completes, so this returns only by raising: the caller
    treats the not-found :class:`httpx.HTTPStatusError` as the deletion having
    completed.

    Args:
        client: SDK client.
        project_id: Identifier of a project the caller saw ``deleting``.
        deadline: Monotonic time to give up at, or None to wait forever.
        timeout: Seconds the caller waits in all, named in the timeout error.

    Raises:
        ProjectDeletionBlockedError: If the deletion waits for a resource
            that is ``failed``, which no further polling clears.
        TimeoutError: If the project still exists at ``deadline``.
        httpx.HTTPStatusError: If a read fails, not found once the project is
            gone.
    """  # noqa: DOC502
    while True:
        project = client.get_project(project_id)

        if project.blockers:
            present = map_resources_by_id(client.project(project_id).list_resources())

            if has_failed_blocker(project.blockers, present):
                raise ProjectDeletionBlockedError(project.name, project.blockers)

        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError(f"project {project_id} still exists after {timeout}s")

        time.sleep(POLL_INTERVAL_SECONDS)


def report_teardown_blocked(error: TeardownBlockedError) -> NoReturn:
    """Report a teardown whose owner cannot finish because a resource it owns failed to tear down.

    Prints the owner's blocked message as the API wrote it, then the failed
    resource's own failure reason.

    Args:
        error: The blocked teardown.

    Raises:
        typer.Exit: Always, with ``FAILURE_EXIT_CODE``.
    """
    error_console.print(f"[red]{escape(error.message)}[/red]")
    if error.reason:
        error_console.print(f"Cause: {escape(error.reason)}")
    raise typer.Exit(FAILURE_EXIT_CODE) from error
