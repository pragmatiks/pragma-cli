#!/usr/bin/env python3
"""Fail when a test file or a repository script breaks the test layout.

``tests`` and ``scripts/tests`` each hold only the ``unit`` and
``integration`` directories. Under them, every file is a ``conftest.py`` or
a ``test_<name>.py`` that defines no class and whose path mirrors a module:
``tests/<layer>/<sub>/test_<name>.py`` tests
``src/<import package>/<sub>/<name>.py``, where the import package is the
one directory in ``src``, and ``scripts/tests/<layer>/<sub>/test_<name>.py``
tests ``scripts/<sub>/<name>.py``. Every Python script under ``scripts``,
outside ``scripts/tests``, has a test file in at least one layer.
``__pycache__`` directories are skipped wherever they sit, and a repository
without ``tests`` skips the source module checks.

Run from the repository root as ``python3 scripts/check_test_files.py``;
prints one line per finding and exits 1 when there is any.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path


REPOSITORY_DIRECTORY = Path(".")
"""The repository root, which holds ``src``, ``tests`` and ``scripts``."""

SOURCE_DIRECTORY = Path("src")
"""Directory holding the repository's one import package, relative to the root."""

TESTS_DIRECTORY = Path("tests")
"""Directory holding the source module test layers, relative to the root."""

SCRIPTS_DIRECTORY = Path("scripts")
"""Directory holding the repository scripts, relative to the root."""

SCRIPT_TESTS_NAME = "tests"
"""Name of the directory under ``scripts`` holding the script test layers."""

LAYERS = ("unit", "integration")
"""Directories allowed directly under ``tests`` and ``scripts/tests``, in the order findings name them."""

CONFTEST_NAME = "conftest.py"
"""Name of a pytest fixture module."""

TEST_FILE_PREFIX = "test_"
"""Prefix of every test module's name."""

BYTECODE_CACHE_NAME = "__pycache__"
"""Name of the directory Python writes compiled modules to, skipped everywhere."""


def compute_source_path(source_directory: Path, test_file: Path, layer_directory: Path) -> Path:
    """Compute the module a test module mirrors.

    Args:
        source_directory: The directory the layer mirrors: the one import
            package under ``src``, or ``scripts``.
        test_file: A ``test_<name>.py`` under the layer.
        layer_directory: ``tests/<layer>`` or ``scripts/tests/<layer>``.

    Returns:
        ``<source directory>/<sub>/<name>.py``.
    """
    relative = test_file.relative_to(layer_directory)

    return source_directory / relative.parent / relative.name.removeprefix(TEST_FILE_PREFIX)


def compute_test_paths(scripts_directory: Path, script: Path) -> list[Path]:
    """Compute the test files that may test a script, one per layer.

    Args:
        scripts_directory: ``scripts``.
        script: A Python script under it, outside ``scripts/tests``.

    Returns:
        ``scripts/tests/<layer>/<sub>/test_<name>.py`` for each layer, in
        layer order.
    """
    relative = script.relative_to(scripts_directory)

    return [
        scripts_directory / SCRIPT_TESTS_NAME / layer / relative.parent / f"{TEST_FILE_PREFIX}{relative.name}"
        for layer in LAYERS
    ]


def check_test_source(test_file: Path, source: str) -> list[str]:
    """Check that a test module's source defines no class.

    Args:
        test_file: The test module, named in each finding.
        source: Its source text.

    Returns:
        One finding per class it defines.
    """
    tree = ast.parse(source, filename=str(test_file))

    return [
        f"{test_file}:{node.lineno}: defines class {node.name}; write tests as module-level functions"
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
    ]


def check_test_module(test_file: Path) -> list[str]:
    """Check that a test module defines no class.

    Args:
        test_file: A test module.

    Returns:
        One finding per class it defines.
    """
    return check_test_source(test_file, test_file.read_text())


def check_layer_file(source_directory: Path, layer_directory: Path, path: Path) -> list[str]:
    """Check one file under a test layer.

    Args:
        source_directory: The directory the layer mirrors: the one import
            package under ``src``, or ``scripts``.
        layer_directory: ``tests/<layer>`` or ``scripts/tests/<layer>``.
        path: A file under the layer.

    Returns:
        The findings for the file.
    """
    if path.name == CONFTEST_NAME:
        return check_test_module(path)

    if not (path.name.startswith(TEST_FILE_PREFIX) and path.suffix == ".py"):
        return [f"{path}: only conftest.py and test_<module>.py files belong under {layer_directory}"]

    source_path = compute_source_path(source_directory, path, layer_directory)
    findings = check_test_module(path)

    if not source_path.is_file():
        findings.insert(0, f"{path}: tests {source_path}, which does not exist")

    return findings


def list_layer_files(layer_directory: Path) -> list[Path]:
    """List the files under a test layer, outside every ``__pycache__``.

    Args:
        layer_directory: ``tests/<layer>`` or ``scripts/tests/<layer>``.

    Returns:
        The files, sorted.
    """
    return [
        path
        for path in sorted(layer_directory.rglob("*"))
        if path.is_file() and BYTECODE_CACHE_NAME not in path.relative_to(layer_directory).parts
    ]


def check_layers(tests_directory: Path, source_directory: Path) -> list[str]:
    """Check every file under a directory of test layers.

    Args:
        tests_directory: ``tests`` or ``scripts/tests``.
        source_directory: The directory its layers mirror: the one import
            package under ``src``, or ``scripts``.

    Returns:
        The findings for the tests.
    """
    findings: list[str] = []

    for child in sorted(tests_directory.iterdir()):
        if child.name == BYTECODE_CACHE_NAME:
            continue

        if child.name not in LAYERS or not child.is_dir():
            findings.append(f"{child}: only the unit and integration directories belong under {tests_directory}")
            continue

        for path in list_layer_files(child):
            findings.extend(check_layer_file(source_directory, child, path))

    return findings


def list_import_packages(source_directory: Path) -> list[Path]:
    """List the directories under ``src``, outside ``__pycache__``.

    Args:
        source_directory: ``src``.

    Returns:
        The directories; empty when there is no ``src``.
    """
    if not source_directory.is_dir():
        return []

    return [path for path in source_directory.iterdir() if path.is_dir() and path.name != BYTECODE_CACHE_NAME]


def check_package_tests(repository_directory: Path) -> list[str]:
    """Check every file under ``tests`` against the one import package.

    Args:
        repository_directory: The repository root.

    Returns:
        The findings for the source module tests; empty when there is no
        ``tests``.
    """
    tests_directory = repository_directory / TESTS_DIRECTORY
    source_directory = repository_directory / SOURCE_DIRECTORY

    if not tests_directory.is_dir():
        return []

    import_packages = list_import_packages(source_directory)

    if len(import_packages) != 1:
        return [f"{tests_directory}: {source_directory} must hold exactly one import package"]

    return check_layers(tests_directory, import_packages[0])


def list_scripts(scripts_directory: Path) -> list[Path]:
    """List the Python scripts under ``scripts``, outside ``scripts/tests``.

    Args:
        scripts_directory: ``scripts``.

    Returns:
        The scripts, sorted.
    """
    return [
        path
        for path in sorted(scripts_directory.rglob("*.py"))
        if path.relative_to(scripts_directory).parts[0] != SCRIPT_TESTS_NAME
    ]


def check_script_coverage(scripts_directory: Path) -> list[str]:
    """Check that every script has a test file in at least one layer.

    Args:
        scripts_directory: ``scripts``.

    Returns:
        One finding per script without a test file.
    """
    findings: list[str] = []

    for script in list_scripts(scripts_directory):
        test_paths = compute_test_paths(scripts_directory, script)

        if not any(path.is_file() for path in test_paths):
            findings.append(f"{script}: has no test file; add {' or '.join(str(path) for path in test_paths)}")

    return findings


def check_script_tests(repository_directory: Path) -> list[str]:
    """Check every file under ``scripts/tests`` and that every script has a test file.

    Args:
        repository_directory: The repository root.

    Returns:
        The findings for the script tests, then one per untested script.
    """
    scripts_directory = repository_directory / SCRIPTS_DIRECTORY
    tests_directory = scripts_directory / SCRIPT_TESTS_NAME
    findings = check_layers(tests_directory, scripts_directory) if tests_directory.is_dir() else []

    return findings + check_script_coverage(scripts_directory)


def main() -> int:
    """Check the repository's tests and scripts.

    Returns:
        0 when the layout holds, else 1.
    """
    findings = check_package_tests(REPOSITORY_DIRECTORY) + check_script_tests(REPOSITORY_DIRECTORY)

    for finding in findings:
        print(finding, file=sys.stderr)

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
