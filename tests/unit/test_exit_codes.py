"""Unit tests of the exit code an API error response maps to."""

from pragma_cli.exit_codes import FAILURE_EXIT_CODE, NOT_FOUND_EXIT_CODE, compute_http_exit_code


def test_not_found_exit_code():
    """A 404 answer exits with the not-found code."""
    assert compute_http_exit_code(404) == NOT_FOUND_EXIT_CODE


def test_other_status_exits_with_failure():
    """Any other error status exits with the failure code."""
    assert compute_http_exit_code(500) == FAILURE_EXIT_CODE
