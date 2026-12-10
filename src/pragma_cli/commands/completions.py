"""CLI auto-completion functions for resource and provider operations."""

from __future__ import annotations

import click
from pragma_sdk import PragmaClient

from pragma_cli.config import get_current_context
from pragma_cli.project_context import resolve_optional_project


def resolve_completion_client(ctx: click.Context | None = None) -> PragmaClient | None:
    """Resolve a client for shell completion from the configured context.

    Args:
        ctx: Click context whose root `--context` option selects the configuration context and whose root
            `--token` option overrides the stored credentials, or None for the current context's credentials.

    Returns:
        PragmaClient instance or None if configuration unavailable.
    """
    try:
        root_ctx = ctx.find_root() if ctx is not None else None
        root_params = root_ctx.params if root_ctx is not None else {}
        context_name, context_config = get_current_context(root_params.get("context"))
        token = root_params.get("token")

        if token:
            return PragmaClient(base_url=context_config.api_url, auth_token=token)

        return PragmaClient(
            base_url=context_config.api_url,
            context=context_name,
            require_auth=False,
        )
    except Exception:
        return None


def completion_provider_ids(ctx: click.Context, incomplete: str):
    """Complete provider identifiers based on deployed providers.

    Args:
        ctx: Active Click context for resolving the selected CLI context.
        incomplete: Partial input to complete against available providers.

    Yields:
        Provider IDs matching the incomplete input.
    """
    client = resolve_completion_client(ctx)
    if client is None:
        return
    try:
        providers = client.list_providers()
    except Exception:
        return

    for provider in providers.items:
        if provider.canonical.lower().startswith(incomplete.lower()):
            yield provider.canonical


def parse_resource_filters(incomplete: str) -> tuple[str | None, str | None]:
    """Parse the provider and resource type a resource identifier completion lists by.

    Args:
        incomplete: Partial input in org/provider/resource/name format.

    Returns:
        The ``org/provider`` filter once the input has two slashes, else None,
        and the resource type filter once it has three, else None.
    """
    slash_count = incomplete.count("/")

    if slash_count < 2:
        return None, None

    if slash_count == 2:
        organization, provider_name, _ = incomplete.split("/", 2)
        return f"{organization}/{provider_name}", None

    organization, provider_name, resource_type, _ = incomplete.split("/", 3)
    return f"{organization}/{provider_name}", resource_type


def build_resource_id_completions(resources: list[dict], incomplete: str) -> list[str]:
    """Build the completions of the next segment of a resource identifier.

    Completion progresses through four levels based on slash count:
    - No slash: organization names, each with a trailing slash
    - One slash: provider names within the organization, each with a trailing slash
    - Two slashes: resource types of the provider, each with a trailing slash
    - Three slashes: resource instance names

    Args:
        resources: Resources of the project, listed with the filters
            :func:`parse_resource_filters` parses from ``incomplete``.
        incomplete: Partial input in org/provider/resource/name format.

    Returns:
        Identifiers whose last segment starts with the input's last segment,
        ignoring case: organizations, providers and resource types sorted and
        unique, resource names in listed order.
    """
    slash_count = incomplete.count("/")

    if slash_count == 0:
        organizations = sorted({
            resource["provider"].split("/")[0] for resource in resources if "/" in resource["provider"]
        })
        return [
            f"{organization}/" for organization in organizations if organization.lower().startswith(incomplete.lower())
        ]

    if slash_count == 1:
        organization, partial = incomplete.split("/", 1)
        provider_names = sorted({
            resource["provider"].split("/")[1]
            for resource in resources
            if "/" in resource["provider"] and resource["provider"].split("/")[0] == organization
        })
        return [
            f"{organization}/{provider_name}/"
            for provider_name in provider_names
            if provider_name.lower().startswith(partial.lower())
        ]

    if slash_count == 2:
        organization, provider_name, partial = incomplete.split("/", 2)
        resource_types = sorted({resource["resource"] for resource in resources})
        return [
            f"{organization}/{provider_name}/{resource_type}/"
            for resource_type in resource_types
            if resource_type.lower().startswith(partial.lower())
        ]

    organization, provider_name, resource_type, partial_name = incomplete.split("/", 3)
    return [
        f"{organization}/{provider_name}/{resource_type}/{resource['name']}"
        for resource in resources
        if resource["name"].lower().startswith(partial_name.lower())
    ]


def completion_resource_ids(ctx: click.Context, incomplete: str):
    """Progressively complete resource identifiers in org/provider/resource/name format.

    Args:
        ctx: Active Click context for resolving the selected project context.
        incomplete: Partial input to complete against available resources.

    Yields:
        The completions of the input's next segment, as
        :func:`build_resource_id_completions` describes; none when no client
        or project resolves or the project's resources cannot be listed.
    """
    client = resolve_completion_client(ctx)
    if client is None:
        return

    project_id = resolve_optional_project(ctx)
    if project_id is None:
        return

    provider, resource_type = parse_resource_filters(incomplete)

    try:
        resources = client.project(project_id).list_resources(provider=provider, resource=resource_type)
    except Exception:
        return

    yield from build_resource_id_completions(resources, incomplete)
