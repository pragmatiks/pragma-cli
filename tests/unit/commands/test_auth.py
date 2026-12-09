"""Unit tests of reading the session token ``auth login --with-token`` takes from stdin."""

import base64
import json
import re

import pytest

from pragma_cli.commands.auth import (
    WITH_TOKEN_EMPTY_MESSAGE,
    WITH_TOKEN_EXPIRED_MESSAGE,
    WITH_TOKEN_MULTIPLE_MESSAGE,
    WITH_TOKEN_NOT_SESSION_MESSAGE,
    parse_stdin_session_token,
)


def encode_segment(payload: bytes) -> str:
    """Encode a token segment as unpadded base64url.

    Args:
        payload: The segment's bytes.

    Returns:
        The encoded segment.
    """
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def build_session_token(claims: dict[str, object]) -> str:
    """Build an unsigned JWT carrying ``claims``.

    Args:
        claims: The token's payload.

    Returns:
        The token, its payload segment unpadded base64url JSON.
    """
    return f"header.{encode_segment(json.dumps(claims).encode())}.signature"


def test_session_token_is_read():
    """The one value on stdin, padded or not, without exp or not expired, is the token, without surrounding space."""
    tokens = [
        build_session_token({"sub": "user_2x"}),
        build_session_token({"sub": "user_2x", "exp": 4102444800}),
    ]

    assert [parse_stdin_session_token(f"  {token}\n") for token in tokens] == tokens


def test_empty_stdin_is_refused():
    """Stdin holding only whitespace has no token."""
    with pytest.raises(ValueError, match=re.escape(WITH_TOKEN_EMPTY_MESSAGE)):
        parse_stdin_session_token(" \n\t")


def test_several_values_are_refused():
    """Stdin holding more than one whitespace-separated value is refused, whatever the values are."""
    token = build_session_token({"sub": "user_2x"})

    with pytest.raises(ValueError, match=re.escape(WITH_TOKEN_MULTIPLE_MESSAGE)):
        parse_stdin_session_token(f"{token} {token}\n")


def test_api_key_is_refused():
    """A value that is not three dot-separated segments, such as an API key, is not a session token."""
    with pytest.raises(ValueError, match=re.escape(WITH_TOKEN_NOT_SESSION_MESSAGE)):
        parse_stdin_session_token("pragma-api-key-without-dots")


def test_payload_not_json_object_is_refused():
    """A token whose payload is not JSON, or is JSON but not an object, is not a session token."""
    for payload in (b"not json", b"[1]"):
        with pytest.raises(ValueError, match=re.escape(WITH_TOKEN_NOT_SESSION_MESSAGE)):
            parse_stdin_session_token(f"header.{encode_segment(payload)}.signature")


def test_expired_session_token_is_refused():
    """A session token whose exp has passed, or is not a number, is refused as expired."""
    for expiry in (0, "soon"):
        with pytest.raises(ValueError, match=re.escape(WITH_TOKEN_EXPIRED_MESSAGE)):
            parse_stdin_session_token(build_session_token({"sub": "user_2x", "exp": expiry}))
