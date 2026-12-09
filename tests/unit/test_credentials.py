"""Unit tests of parsing the stored credentials file."""

from pragma_cli.credentials import parse_credentials_text


def test_credentials_text_parses():
    """Each ``<context>=<token>`` line with a context name, split at the first ``=`` and stripped, is a token."""
    text = "# saved by pragma\n\n default = token.one \nnot an entry\n = orphan\nstaging=abc==\n"

    assert parse_credentials_text(text) == {"default": "token.one", "staging": "abc=="}
