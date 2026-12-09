#!/usr/bin/env python3
"""Fail when a file under ``tests`` breaks the test layout.

``tests`` holds only the ``unit`` and ``integration`` directories. Under
them, every file is a ``conftest.py`` or a ``test_<name>.py`` whose path
mirrors a source module: ``tests/<layer>/<sub>/test_<name>.py`` tests
``src/<import package>/<sub>/<name>.py``, where the import package is the
one directory in ``src``. A test file defines no class.

Run from the repository root as ``python3 scripts/check_test_files.py``;
prints one line per finding and exits 1 when there is any.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path


REPOSITORY_DIRECTORY = Path(".")
"""The repository root, which holds ``src`` and ``tests``."""

LAYERS = frozenset({"unit", "integration"})
"""Directories allowed directly under ``tests``."""

CONFTEST_NAME = "conftest.py"
"""Name of a pytest fixture module."""

TEST_FILE_PREFIX = "test_"
"""Prefix of every test module's name."""


def compute_source_path(import_package: Path, test_file: Path, layer_directory: Path) -> Path:
    """Compute the source module a test module mirrors.

    Args:
        import_package: The one import package under ``src``.
        test_file: A ``test_<name>.py`` under the layer.
        layer_directory: ``tests/<layer>``.

    Returns:
        ``src/<import package>/<sub>/<name>.py``.
    """
    relative = test_file.relative_to(layer_directory)

    return import_package / relative.parent / relative.name.removeprefix(TEST_FILE_PREFIX)


def check_test_module(test_file: Path) -> list[str]:
    """Check that a test module defines no class.

    Args:
        test_file: A test module.

    Returns:
        One finding per class it defines.
    """
    tree = ast.parse(test_file.read_text(), filename=str(test_file))

    return [
        f"{test_file}:{node.lineno}: defines class {node.name}; write tests as module-level functions"
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
    ]


def check_layer_file(import_package: Path, layer_directory: Path, path: Path) -> list[str]:
    """Check one file under a test layer.

    Args:
        import_package: The one import package under ``src``.
        layer_directory: ``tests/<layer>``.
        path: A file under the layer.

    Returns:
        The findings for the file.
    """
    if path.name == CONFTEST_NAME:
        return check_test_module(path)

    if not (path.name.startswith(TEST_FILE_PREFIX) and path.suffix == ".py"):
        return [f"{path}: only conftest.py and test_<module>.py files belong under {layer_directory}"]

    source_path = compute_source_path(import_package, path, layer_directory)
    findings = check_test_module(path)

    if not source_path.is_file():
        findings.insert(0, f"{path}: tests {source_path}, which does not exist")

    return findings


def check_tests(repository_directory: Path) -> list[str]:
    """Check every file under ``tests``.

    Args:
        repository_directory: The repository root, which holds ``src`` and ``tests``.

    Returns:
        The findings for the tests.
    """
    tests_directory = repository_directory / "tests"
    import_packages = [path for path in (repository_directory / "src").iterdir() if path.is_dir()]

    if len(import_packages) != 1:
        return [f"{tests_directory}: {repository_directory / 'src'} must hold exactly one import package"]

    findings: list[str] = []

    for child in sorted(tests_directory.iterdir()):
        if child.name not in LAYERS or not child.is_dir():
            findings.append(f"{child}: only the unit and integration directories belong under {tests_directory}")
            continue

        for path in sorted(child.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                findings.extend(check_layer_file(import_packages[0], child, path))

    return findings


def main() -> int:
    """Check the repository's tests.

    Returns:
        0 when the layout holds, else 1.
    """
    if not (REPOSITORY_DIRECTORY / "tests").is_dir():
        return 0

    findings = check_tests(REPOSITORY_DIRECTORY)

    for finding in findings:
        print(finding, file=sys.stderr)

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
