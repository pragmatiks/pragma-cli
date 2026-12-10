"""Unit tests of the confirmation flags a project deletion accepts."""

import click
import pytest

from pragma_cli.commands.projects import check_confirmation_flags


def test_yes_requires_confirm():
    """``--yes`` without ``--confirm`` is a usage error."""
    with pytest.raises(click.UsageError, match="--confirm <name> is required with --yes."):
        check_confirmation_flags(yes=True, confirm=None)


def test_confirm_requires_yes():
    """``--confirm`` without ``--yes`` is a usage error."""
    with pytest.raises(click.UsageError, match="--confirm can only be used together with --yes."):
        check_confirmation_flags(yes=False, confirm="demo")


def test_paired_confirmation_flags():
    """``--yes`` with ``--confirm``, or neither, is accepted."""
    assert [check_confirmation_flags(yes, confirm) for yes, confirm in ((True, "demo"), (False, None))] == [None, None]
