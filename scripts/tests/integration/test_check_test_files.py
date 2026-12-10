"""Integration tests of the test layout check over repository trees under ``tmp_path``."""

from pathlib import Path

import check_test_files


def write_files(root: Path, *relative_paths: str) -> None:
    """Write an empty file at each path under a root, creating its parent directories.

    Args:
        root: The directory the paths are relative to.
        *relative_paths: The files to write.
    """
    for relative_path in relative_paths:
        path = root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")


def test_check_package_tests_passes_without_tests_directory(tmp_path: Path) -> None:
    """A repository without ``tests`` has no source module test findings."""
    write_files(tmp_path, "src/pragma_example/module.py")

    assert check_test_files.check_package_tests(tmp_path) == []


def test_check_package_tests_requires_import_package(tmp_path: Path) -> None:
    """``tests`` without an import package under ``src`` is a finding."""
    write_files(tmp_path, "tests/unit/test_module.py")

    assert check_test_files.check_package_tests(tmp_path) == [
        f"{tmp_path / 'tests'}: {tmp_path / 'src'} must hold exactly one import package"
    ]


def test_check_package_tests_skips_bytecode_caches(tmp_path: Path) -> None:
    """``__pycache__`` directories under ``src``, ``tests`` and a layer are never findings."""
    write_files(
        tmp_path,
        "src/__pycache__/stale.pyc",
        "src/pragma_example/module.py",
        "tests/__pycache__/conftest.cpython-313.pyc",
        "tests/unit/__pycache__/test_module.cpython-313.pyc",
        "tests/unit/test_module.py",
    )

    assert check_test_files.check_package_tests(tmp_path) == []


def test_check_package_tests_flags_stray_directory(tmp_path: Path) -> None:
    """A directory under ``tests`` other than the two layers is a finding."""
    write_files(tmp_path, "src/pragma_example/module.py", "tests/e2e/test_module.py")

    assert check_test_files.check_package_tests(tmp_path) == [
        f"{tmp_path / 'tests/e2e'}: only the unit and integration directories belong under {tmp_path / 'tests'}"
    ]


def test_check_package_tests_flags_non_test_file(tmp_path: Path) -> None:
    """A layer file that is neither ``conftest.py`` nor a ``test_<name>.py`` is a finding."""
    write_files(tmp_path, "src/pragma_example/module.py", "tests/unit/helpers.py")

    assert check_test_files.check_package_tests(tmp_path) == [
        f"{tmp_path / 'tests/unit/helpers.py'}: only conftest.py and test_<module>.py files belong under"
        f" {tmp_path / 'tests/unit'}"
    ]


def test_check_package_tests_flags_class_in_conftest(tmp_path: Path) -> None:
    """A class in a layer's ``conftest.py`` is a finding."""
    write_files(tmp_path, "src/pragma_example/module.py")
    conftest = tmp_path / "tests/integration/conftest.py"
    conftest.parent.mkdir(parents=True)
    conftest.write_text("class Fixtures:\n    pass\n")

    assert check_test_files.check_package_tests(tmp_path) == [
        f"{conftest}:1: defines class Fixtures; write tests as module-level functions"
    ]


def test_check_script_tests_flags_untested_script(tmp_path: Path) -> None:
    """A script without a test file in either layer is a finding naming both candidates."""
    write_files(tmp_path, "scripts/tool.py", "scripts/tasks/run_tool.sh")

    assert check_test_files.check_script_tests(tmp_path) == [
        f"{tmp_path / 'scripts/tool.py'}: has no test file; add {tmp_path / 'scripts/tests/unit/test_tool.py'}"
        f" or {tmp_path / 'scripts/tests/integration/test_tool.py'}"
    ]


def test_check_script_tests_accepts_test_in_one_layer(tmp_path: Path) -> None:
    """A script whose test file sits in only one layer passes."""
    write_files(tmp_path, "scripts/cloud/relay.py", "scripts/tests/integration/cloud/test_relay.py")

    assert check_test_files.check_script_tests(tmp_path) == []


def test_check_script_tests_flags_orphan_test(tmp_path: Path) -> None:
    """A script test whose script does not exist is a finding."""
    write_files(tmp_path, "scripts/tests/unit/test_removed.py")

    assert check_test_files.check_script_tests(tmp_path) == [
        f"{tmp_path / 'scripts/tests/unit/test_removed.py'}: tests {tmp_path / 'scripts/removed.py'},"
        " which does not exist"
    ]
