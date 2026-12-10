"""Unit tests of the redundancy verdict and the per-test summary over given arc sets."""

from __future__ import annotations

import check_test_redundancy


FIRST_ARC = ("module.py", (1, 2))
"""An arc of a measured module."""

SECOND_ARC = ("module.py", (2, 3))
"""Another arc of the same module."""


def test_compute_redundant_tests_sets_tests_aside_fewest_arcs_first() -> None:
    """Tests are set aside fewest arcs first, then by id, while every arc they cover stays covered by a kept test."""
    test_arcs = {
        "test_wide_c": frozenset({FIRST_ARC, SECOND_ARC}),
        "test_narrow": frozenset({FIRST_ARC}),
        "test_wide_a": frozenset({FIRST_ARC, SECOND_ARC}),
    }

    assert check_test_redundancy.compute_redundant_tests(test_arcs) == ["test_narrow", "test_wide_a"]


def test_format_test_summary_counts_arcs_no_other_test_covers() -> None:
    """Each test's line, in test id order, counts its arcs and the arcs no other test covers."""
    test_arcs = {"test_b": frozenset({FIRST_ARC, SECOND_ARC}), "test_a": frozenset({FIRST_ARC})}

    assert check_test_redundancy.format_test_summary(test_arcs) == [
        "test_a  arcs=1  unique=0",
        "test_b  arcs=2  unique=1",
    ]
