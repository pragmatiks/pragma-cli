"""Unit tests of the CLI configuration model, its parsing and context selection."""

import re
from pathlib import Path

import pytest

from pragma_cli.config import (
    ConfigPaths,
    ContextConfig,
    MalformedConfigError,
    PragmaConfig,
    UnknownContextError,
    compute_config_paths,
    is_valid_api_url,
    parse_config_text,
    select_context,
)


CONFIG = PragmaConfig(
    current_context="default",
    contexts={
        "default": ContextConfig(api_url="https://api.pragmatiks.io"),
        "local": ContextConfig(api_url="http://localhost:8000", project="demo"),
    },
)

CONFIG_FILE = Path("/home/user/.config/pragma/config")


def refuse_home() -> Path:
    """Stand in for the home directory lookup where ``XDG_CONFIG_HOME`` makes it unneeded.

    Raises:
        AssertionError: Always, so a test fails when the home directory is looked up.
    """
    raise AssertionError("the home directory was looked up")


def test_explicit_auth_url_wins():
    """A context's explicit auth URL is used as is."""
    context = ContextConfig(api_url="https://api.pragmatiks.io", auth_url="https://login.example.com")

    assert context.derive_auth_url() == "https://login.example.com"


def test_local_api_derives_local_auth_url():
    """A local API URL derives the local web app as the auth URL."""
    assert ContextConfig(api_url="http://127.0.0.1:8000").derive_auth_url() == "http://localhost:3000"


def test_api_host_derives_app_host():
    """A hosted API URL derives the auth URL by replacing the api host prefix with app."""
    assert ContextConfig(api_url="https://api.pragmatiks.io").derive_auth_url() == "https://app.pragmatiks.io"


def test_config_paths_follow_xdg_config_home():
    """The paths sit under ``XDG_CONFIG_HOME/pragma``, else ``~/.config/pragma``, home looked up only then."""
    assert compute_config_paths("/xdg", refuse_home) == ConfigPaths(
        directory=Path("/xdg/pragma"),
        config_file=Path("/xdg/pragma/config"),
        lock_file=Path("/xdg/pragma/config.lock"),
        credentials_file=Path("/xdg/pragma/credentials"),
    )
    assert [compute_config_paths(unset, lambda: Path("/home/user")).directory for unset in (None, "")] == [
        Path("/home/user/.config/pragma"),
        Path("/home/user/.config/pragma"),
    ]


def test_blank_config_text_is_the_default_config():
    """Empty or whitespace-only text is the built-in configuration: one default context on the production API."""
    default = PragmaConfig(
        current_context="default",
        contexts={"default": ContextConfig(api_url="https://api.pragmatiks.io")},
    )

    assert [parse_config_text(text, CONFIG_FILE) for text in ("", " \n\t")] == [default, default]


def test_config_text_parses():
    """A YAML document with a current context and its contexts parses into the configuration."""
    text = (
        "current_context: default\n"
        "contexts:\n"
        "  default:\n"
        "    api_url: https://api.pragmatiks.io\n"
        "  local:\n"
        "    api_url: http://localhost:8000\n"
        "    project: demo\n"
    )

    assert parse_config_text(text, CONFIG_FILE) == CONFIG


def test_invalid_yaml_is_malformed():
    """Text that is not YAML is a malformed configuration, named by the path it was read from."""
    with pytest.raises(MalformedConfigError, match=re.escape(f"config file at {CONFIG_FILE} is malformed")):
        parse_config_text("contexts: [default", CONFIG_FILE)


def test_config_missing_fields_is_malformed():
    """YAML that misses a required field is a malformed configuration."""
    with pytest.raises(MalformedConfigError, match="current_context"):
        parse_config_text("contexts: {}\n", CONFIG_FILE)


def test_select_existing_context():
    """Selecting a context returns the configuration's own context object."""
    assert select_context(CONFIG, "local") is CONFIG.contexts["local"]


def test_select_unknown_context():
    """Selecting an unknown context names it and every context that exists."""
    with pytest.raises(UnknownContextError, match="Context 'staging' not found. Available contexts: default, local"):
        select_context(CONFIG, "staging")


def test_api_url_rule():
    """Only an http or https URL with a host can serve as an API URL."""
    accepted = ["https://api.pragmatiks.io", "http://localhost:8000"]
    refused = ["ftp://api.pragmatiks.io", "https://", "http://[::1"]

    assert [url for url in accepted + refused if is_valid_api_url(url)] == accepted
