"""Test harness of the CLI: the size of each test layer and the run ceiling.

Every test lives under ``tests/<layer>`` or, for the repository scripts,
``scripts/tests/<layer>``, where the layer is ``unit`` or ``integration``.
Collection marks a unit test ``small`` and an integration test ``medium``,
so pytest-test-categories enforces each layer's limits in strict mode; a
test anywhere else stops the run. A run whose wall clock passes
``--run-ceiling-seconds`` fails.
"""

from __future__ import annotations

import time

import pytest


LAYER_SIZE_MARKERS = {"unit": pytest.mark.small, "integration": pytest.mark.medium}
"""Size marker of each test layer, keyed by the directory under ``tests`` or ``scripts/tests``."""

RUN_STARTED_AT = pytest.StashKey[float]()
"""Monotonic time the test session started at."""


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add the run ceiling option.

    Args:
        parser: The pytest option parser.
    """
    parser.addoption(
        "--run-ceiling-seconds",
        type=float,
        required=True,
        help="Fail the run when its wall clock passes this many seconds.",
    )


def pytest_sessionstart(session: pytest.Session) -> None:
    """Record when the run started.

    Args:
        session: The test session.
    """
    session.config.stash[RUN_STARTED_AT] = time.monotonic()


def pytest_itemcollected(item: pytest.Item) -> None:
    """Mark a test with its layer's size.

    Args:
        item: A collected test.

    Raises:
        pytest.UsageError: If the test is not under ``tests/<layer>`` or
            ``scripts/tests/<layer>``.
    """
    marker = LAYER_SIZE_MARKERS.get(derive_layer(item.path.relative_to(item.config.rootpath).parts))

    if marker is None:
        raise pytest.UsageError(
            f"{item.nodeid} is outside tests/<layer> and scripts/tests/<layer>, where the layer is unit or integration"
        )

    item.add_marker(marker)


def derive_layer(parts: tuple[str, ...]) -> str | None:
    """Name the layer directory a test file sits in.

    Args:
        parts: The test file's path parts, relative to the repository root.

    Returns:
        The directory under ``tests`` or ``scripts/tests`` holding the test,
        or None when the file is under neither.
    """
    if len(parts) > 2 and parts[0] == "tests":
        return parts[1]

    if len(parts) > 3 and parts[0] == "scripts" and parts[1] == "tests":
        return parts[2]

    return None


def pytest_sessionfinish(session: pytest.Session) -> None:
    """Fail the run when its wall clock passed the run ceiling.

    Args:
        session: The test session.
    """
    ceiling_seconds = session.config.getoption("--run-ceiling-seconds")
    elapsed_seconds = time.monotonic() - session.config.stash[RUN_STARTED_AT]

    if elapsed_seconds <= ceiling_seconds:
        return

    writer = session.config.get_terminal_writer()
    writer.line()
    writer.line(f"Run took {elapsed_seconds:.2f} s, over its {ceiling_seconds:g} s ceiling.", red=True)
    session.exitstatus = pytest.ExitCode.TESTS_FAILED
