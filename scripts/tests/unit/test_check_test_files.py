"""Unit tests of the test layout check's pure rules: the path mirror and the class ban."""

from pathlib import Path

import check_test_files


def test_compute_source_path_mirrors_script_sub_directory() -> None:
    """A script test under a sub-directory of its layer mirrors the script in the same sub-directory."""
    source_path = check_test_files.compute_source_path(
        Path("scripts"), Path("scripts/tests/unit/cloud/test_relay.py"), Path("scripts/tests/unit")
    )

    assert source_path == Path("scripts/cloud/relay.py")


def test_compute_test_paths_names_one_test_file_per_layer() -> None:
    """A script may be tested by its mirrored test file in the unit or the integration layer."""
    test_paths = check_test_files.compute_test_paths(Path("scripts"), Path("scripts/cloud/relay.py"))

    assert test_paths == [
        Path("scripts/tests/unit/cloud/test_relay.py"),
        Path("scripts/tests/integration/cloud/test_relay.py"),
    ]


def test_check_test_source_flags_class() -> None:
    """A class in a test module's source is a finding naming its line."""
    source = '"""Tests."""\n\n\nclass TestRelay:\n    pass\n'

    findings = check_test_files.check_test_source(Path("test_relay.py"), source)

    assert findings == ["test_relay.py:4: defines class TestRelay; write tests as module-level functions"]
