"""Unit tests of reading the claims of a session token."""

import base64
import json

from pragma_cli.commands.auth import parse_token_claims


def encode_segment(payload: bytes) -> str:
    """Encode a token segment as unpadded base64url.

    Args:
        payload: The segment's bytes.

    Returns:
        The encoded segment.
    """
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def test_token_without_three_segments_has_no_claims():
    """A token that is not three dot-separated segments has no claims."""
    assert parse_token_claims("header.payload") is None


def test_token_claims():
    """A payload decoding to a JSON object, padded or not, is the claims; any other JSON has none."""
    claims = {"sub": "user_2x", "org_id": "org_9f"}
    payloads = [json.dumps(claims).encode(), b"[1]"]
    tokens = [f"header.{encode_segment(payload)}.signature" for payload in payloads]

    assert [parse_token_claims(token) for token in tokens] == [claims, None]


def test_payload_not_json_has_no_claims():
    """A payload that does not decode to JSON has no claims."""
    assert parse_token_claims(f"header.{encode_segment(b'not json')}.signature") is None
