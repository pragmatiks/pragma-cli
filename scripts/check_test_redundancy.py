#!/usr/bin/env python3
"""Fail when a test of one layer covers nothing the layer's other tests do not.

Reads a coverage data file written by one layer's run under
``pytest --cov --cov-context=test`` with branch coverage of the product
packages and the repository scripts, and compares the tests by the arcs
their ``run`` phase covers.

The verdict is a canonical elimination: tests are visited fewest arcs
first, then by test id, and a test is flagged, and set aside, when every
arc it covers is still covered by another test not yet set aside. Deleting
every flagged test together therefore keeps the layer's arc union, and no
kept test is redundant among the kept ones.

Determinism contract:
    * The verdict depends only on each test's set of arcs and on the test
      ids, never on execution order.
    * Only ``run`` contexts count, so fixture setup and teardown never make
      a test unique or redundant.
    * Only the product packages and the repository scripts are measured,
      never a test file, so a test's own lines never count.
    * Imports happen at collection, outside every test context.
    * An integration test awaits or cancels every task it starts before it
      returns; a task left running would credit its arcs to the next test.
    * A timing-dependent path is forced, never left to chance.
    * Collection order is fixed, so lazy first-call work in product code
      always lands in the same test.

Note:
    Coverage tracks arcs between lines, so cases that differ only inside
    one line (a conditional expression, ``a or b``, a chained comparison)
    are one arc: one test per such line.

Run as ``python scripts/check_test_redundancy.py <coverage data file>``;
exits 1 when a test is flagged or the file holds no test context.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter

from coverage import CoverageData


RUN_CONTEXT_SUFFIX = "|run"
"""Suffix pytest-cov gives the context of a test's call phase."""

type Arc = tuple[str, tuple[int, int]]
"""One arc of one measured file: the file and its from and to line numbers."""


def read_test_arcs(coverage_file: str) -> dict[str, frozenset[Arc]]:
    """Read the arcs each test's run phase covered from one layer's coverage data file.

    Args:
        coverage_file: Path of the coverage data file.

    Returns:
        Each test id with the arcs its ``run`` context covers; empty when
        the file holds no test context.
    """
    database = CoverageData(basename=coverage_file)
    database.read()
    test_arcs: dict[str, frozenset[Arc]] = {}
    files = sorted(database.measured_files())

    for context in sorted(database.measured_contexts()):
        if not context.endswith(RUN_CONTEXT_SUFFIX):
            continue

        database.set_query_contexts([f"^{re.escape(context)}$"])
        test_arcs[context.removesuffix(RUN_CONTEXT_SUFFIX)] = frozenset(
            (file, arc) for file in files for arc in database.arcs(file) or []
        )

    return test_arcs


def compute_redundant_tests(test_arcs: dict[str, frozenset[Arc]]) -> list[str]:
    """Pick the tests whose deletion, all together, keeps the layer's arc union.

    Args:
        test_arcs: Each test id with the arcs it covers.

    Returns:
        The flagged test ids, sorted.
    """
    counts = Counter(arc for arcs in test_arcs.values() for arc in arcs)
    flagged: list[str] = []

    for test_id in sorted(test_arcs, key=lambda candidate: (len(test_arcs[candidate]), candidate)):
        arcs = test_arcs[test_id]

        if all(counts[arc] >= 2 for arc in arcs):
            flagged.append(test_id)
            counts.subtract(arcs)

    return sorted(flagged)


def format_test_summary(test_arcs: dict[str, frozenset[Arc]]) -> list[str]:
    """Format each test's arc count and the arcs no other test covers.

    Args:
        test_arcs: Each test id with the arcs it covers.

    Returns:
        One line per test, sorted by test id.
    """
    counts = Counter(arc for arcs in test_arcs.values() for arc in arcs)

    return [
        f"{test_id}  arcs={len(arcs)}  unique={sum(1 for arc in arcs if counts[arc] == 1)}"
        for test_id, arcs in sorted(test_arcs.items())
    ]


def main(arguments: list[str]) -> int:
    """Check one layer's coverage data for redundant tests.

    Args:
        arguments: The command-line arguments, without the program name.

    Returns:
        0 when every test covers an arc the kept tests do not, else 1.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("coverage_file", help="Coverage data file of one layer's run.")
    options = parser.parse_args(arguments)

    test_arcs = read_test_arcs(options.coverage_file)

    if not test_arcs:
        print(f"{options.coverage_file} holds no test context; run pytest with --cov-context=test.", file=sys.stderr)
        return 1

    for line in format_test_summary(test_arcs):
        print(line)

    redundant = compute_redundant_tests(test_arcs)

    for test_id in redundant:
        print(
            f"{test_id}: covers nothing the kept tests of this layer do not; "
            "deleting every flagged test keeps the layer's coverage",
            file=sys.stderr,
        )

    if redundant:
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
