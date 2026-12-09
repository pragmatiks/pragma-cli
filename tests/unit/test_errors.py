"""Unit tests of how API, request, response and file errors are described."""

import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from pragma_cli.config import ConfigPaths, PragmaConfig
from pragma_cli.errors import (
    LOGIN_REQUIRED_MESSAGE,
    format_api_error,
    format_file_error_hint,
    format_os_error_reason,
    format_request_base_url,
    format_request_failure,
    format_storage_request_failure,
    format_unreadable_response_reason,
    is_connection_failure,
)


REQUEST = httpx.Request("GET", "https://api.pragmatiks.io/resources")
"""The request every error below was raised for."""

CONFIG_PATHS = ConfigPaths(
    directory=Path("/home/user/.config/pragma"),
    config_file=Path("/home/user/.config/pragma/config"),
    lock_file=Path("/home/user/.config/pragma/config.lock"),
    credentials_file=Path("/home/user/.config/pragma/credentials"),
)
"""The configuration paths the file error hints below compare against."""


def build_status_error(response: httpx.Response) -> httpx.HTTPStatusError:
    """Build the error raised for an error response to ``REQUEST``.

    Args:
        response: The API's error response.

    Returns:
        The status error carrying the response.
    """
    return httpx.HTTPStatusError("error response", request=REQUEST, response=response)


def test_unauthorized_asks_for_login():
    """A 401 answer asks the user to log in, whatever the body says."""
    error = build_status_error(httpx.Response(401, json={"detail": "token expired"}, request=REQUEST))

    assert format_api_error(error) == LOGIN_REQUIRED_MESSAGE


def test_string_detail_is_the_message():
    """A string detail in the body is the message."""
    error = build_status_error(httpx.Response(409, json={"detail": "resource exists"}, request=REQUEST))

    assert format_api_error(error) == "resource exists"


def test_detail_message_is_the_message():
    """A detail object's string message is the message."""
    detail = {"message": "provider not installed", "code": "provider_not_installed"}
    error = build_status_error(httpx.Response(422, json={"detail": detail}, request=REQUEST))

    assert format_api_error(error) == "provider not installed"


def test_non_json_body_names_status():
    """A body that is not JSON falls back to the status, reason and URL."""
    error = build_status_error(httpx.Response(502, content=b"<html>Bad Gateway</html>", request=REQUEST))

    assert format_api_error(error) == "502 Bad Gateway for https://api.pragmatiks.io/resources"


def test_non_object_body_names_status():
    """A JSON body that is not an object falls back to the status, reason and URL."""
    error = build_status_error(httpx.Response(500, json=["unexpected"], request=REQUEST))

    assert format_api_error(error) == "500 Internal Server Error for https://api.pragmatiks.io/resources"


def test_body_without_message_names_status():
    """A JSON object without a string detail or detail message falls back to the status, reason and URL."""
    error = build_status_error(httpx.Response(400, json={"detail": {"code": "invalid"}}, request=REQUEST))

    assert format_api_error(error) == "400 Bad Request for https://api.pragmatiks.io/resources"


@pytest.mark.parametrize(
    ("error", "phrase"),
    [
        (httpx.ConnectError("refused", request=REQUEST), "the API could not be reached"),
        (httpx.WriteTimeout("write", request=REQUEST), "sending to the API timed out"),
        (httpx.PoolTimeout("pool", request=REQUEST), "the connection to the API timed out"),
        (httpx.ReadError("reset", request=REQUEST), "the connection to the API broke off"),
        (
            httpx.LocalProtocolError("bad header", request=REQUEST),
            "the request could not be sent because it is invalid",
        ),
        (
            httpx.RemoteProtocolError("closed", request=REQUEST),
            "the connection closed before the API answered",
        ),
    ],
    ids=["connect", "write-timeout", "other-timeout", "network", "local-protocol", "remote-protocol"],
)
def test_known_request_failure(error, phrase):
    """A request failure of a known kind is described by what happened on the way to the API."""
    assert format_request_failure(error) == phrase


def test_unknown_request_failure_names_cause():
    """A request failure of another kind names its type and detail."""
    error = httpx.UnsupportedProtocol("Request URL has an unsupported protocol 'ftp://'.", request=REQUEST)

    assert format_request_failure(error) == (
        "the connection to the API failed (UnsupportedProtocol: Request URL has an unsupported protocol 'ftp://')"
    )


def test_storage_answer_unreadable():
    """A storage answer that cannot be decoded says it could not be read."""
    error = httpx.DecodingError("bad gzip", request=REQUEST)

    assert format_storage_request_failure(error) == "storage's answer could not be read"


def test_storage_write_broke_off():
    """A connection to storage that breaks off while sending says so."""
    error = httpx.WriteError("broken pipe", request=REQUEST)

    assert format_storage_request_failure(error) == "the connection to storage broke off while sending"


def test_storage_known_request_failure():
    """A storage request failure of a known kind is described with storage as the recipient."""
    error = httpx.ReadTimeout("read", request=REQUEST)

    assert format_storage_request_failure(error) == "storage did not answer in time"


def test_storage_unknown_request_failure_names_type():
    """A storage request failure of another kind names only its type."""
    error = httpx.UnsupportedProtocol("unsupported", request=REQUEST)

    assert format_storage_request_failure(error) == "the connection to storage failed (UnsupportedProtocol)"


def test_unsent_request_is_connection_failure():
    """A request that never reached the API is a connection failure."""
    assert is_connection_failure(httpx.ConnectTimeout("connect", request=REQUEST)) is True


def test_failure_once_connected_kinds():
    """A timeout, network or protocol error once connected is no connection failure; any other error is."""
    errors = [
        httpx.ReadTimeout("read", request=REQUEST),
        httpx.ReadError("reset", request=REQUEST),
        httpx.RemoteProtocolError("closed", request=REQUEST),
        httpx.ProxyError("proxy refused", request=REQUEST),
    ]

    assert [is_connection_failure(error) for error in errors] == [False, False, False, True]


def test_base_url_without_host_is_unknown():
    """A request URL without a scheme or host has an unknown base URL."""
    error = httpx.ConnectError("refused", request=httpx.Request("GET", "/resources"))

    assert format_request_base_url(error) == "unknown"


def test_base_url_keeps_explicit_port():
    """The base URL is the scheme and host, with the port only when the URL names one."""
    urls = ["http://localhost:8000/resources", "https://api.pragmatiks.io/resources"]
    errors = [httpx.ConnectError("refused", request=httpx.Request("GET", url)) for url in urls]

    assert [format_request_base_url(error) for error in errors] == [
        "http://localhost:8000",
        "https://api.pragmatiks.io",
    ]


def test_validation_failure_reason_lists_fields():
    """A validation failure lists each failing field's dotted location and message, or the message alone."""
    failures = []
    for data in ({"contexts": {"local": {}}}, None):
        with pytest.raises(ValidationError) as failure:
            PragmaConfig.model_validate(data)
        failures.append(failure.value)

    assert [format_unreadable_response_reason(failure) for failure in failures] == [
        "current_context: Field required; contexts.local.api_url: Field required",
        "Input should be a valid dictionary or instance of PragmaConfig",
    ]


def test_other_unreadable_response_reason():
    """Any other unreadable response is described by the error's own text."""
    error = json.JSONDecodeError("Expecting value", "<html>", 0)

    assert format_unreadable_response_reason(error) == "Expecting value: line 1 column 1 (char 0)"


def test_os_error_reason():
    """An OS error is described by its system message, or its type when it carries none."""
    errors = [PermissionError(13, "Permission denied"), IsADirectoryError()]

    assert [format_os_error_reason(error) for error in errors] == ["Permission denied", "IsADirectoryError"]


def test_configuration_directory_error_hints_at_xdg_config_home():
    """An error naming the configuration directory or a file in it also points at XDG_CONFIG_HOME."""
    failing_paths = [CONFIG_PATHS.directory, CONFIG_PATHS.config_file, CONFIG_PATHS.credentials_file]
    hint = (
        "Check file permissions and that the directory exists. "
        "You can set XDG_CONFIG_HOME to override the default config location."
    )

    assert [format_file_error_hint(path, CONFIG_PATHS) for path in failing_paths] == [hint, hint, hint]


def test_other_file_error_hint():
    """An error naming a file outside the configuration directory only asks to check permissions and the directory."""
    failing_paths = [Path("/home/user/manifest.yaml"), Path("/home/user/.config/pragma-other/config")]
    hint = "Check file permissions and that the directory exists."

    assert [format_file_error_hint(path, CONFIG_PATHS) for path in failing_paths] == [hint, hint]
