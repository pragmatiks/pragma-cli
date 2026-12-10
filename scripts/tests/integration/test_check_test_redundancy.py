"""Integration tests of the redundancy gate over a real coverage data file."""

from __future__ import annotations

from pathlib import Path

import pytest
from coverage import CoverageData

import check_test_redundancy


def write_coverage_data(coverage_file: Path, context_arcs: dict[str, dict[str, list[tuple[int, int]]]]) -> None:
    """Write a coverage data file holding arcs measured under named contexts.

    Args:
        coverage_file: Path of the data file to write.
        context_arcs: Each context's arcs, keyed by context, then by measured file.
    """
    database = CoverageData(basename=str(coverage_file))

    for context, arcs in context_arcs.items():
        database.set_context(context)
        database.add_arcs(arcs)

    database.write()


@pytest.mark.parametrize(
    ("context_arcs", "expected_exit", "expected_error"),
    [
        ({"tests/unit/test_module.py::test_one|setup": {"module.py": [(1, 2)]}}, 1, "holds no test context"),
        (
            {
                "tests/unit/test_module.py::test_one|run": {"module.py": [(1, 2), (2, 3)]},
                "tests/unit/test_module.py::test_two|run": {"module.py": [(1, 2)]},
            },
            1,
            "test_two: covers nothing the kept tests",
        ),
        (
            {
                "tests/unit/test_module.py::test_one|run": {"module.py": [(1, 2)]},
                "tests/unit/test_module.py::test_two|run": {"module.py": [(2, 3)]},
            },
            0,
            "",
        ),
    ],
    ids=["setup-context-only", "redundant-test", "every-test-unique"],
)
def test_main_exit_codes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    context_arcs: dict[str, dict[str, list[tuple[int, int]]]],
    expected_exit: int,
    expected_error: str,
) -> None:
    """The gate exits 1 when only setup contexts were recorded or a test is redundant, else 0."""
    coverage_file = tmp_path / ".coverage"
    write_coverage_data(coverage_file, context_arcs)

    exit_code = check_test_redundancy.main([str(coverage_file)])

    assert exit_code == expected_exit
    assert expected_error in capsys.readouterr().err
