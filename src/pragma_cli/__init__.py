"""CLI global client management."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from pragma_sdk import PragmaClient


shared_client: PragmaClient | None = None
client_factory: Callable[[], PragmaClient] | None = None


def get_client() -> PragmaClient:
    """Get the shared client, building it with the factory on first use.

    Returns:
        The PragmaClient instance every command shares.

    Raises:
        RuntimeError: If no client factory was set via ``set_client_factory``.
        UnknownContextError: On first use, if the context the factory builds
            the client for is not in the configuration.
    """  # noqa: DOC502
    global shared_client

    if shared_client is None:
        if client_factory is None:
            raise RuntimeError("Client not initialized. This should not happen.")

        shared_client = client_factory()

    return shared_client


def set_client_factory(factory: Callable[[], PragmaClient]) -> None:
    """Set how the shared client is built, and drop any client built before.

    Args:
        factory: Zero-argument callable building the PragmaClient; it may
            raise for an unknown context or a malformed config, which then
            surfaces from the first ``get_client`` call.
    """
    global shared_client, client_factory
    shared_client = None
    client_factory = factory
