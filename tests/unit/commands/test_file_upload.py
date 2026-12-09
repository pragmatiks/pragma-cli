"""Unit tests of how a file upload names file types, sizes and request failures."""

import stat

import httpx

from pragma_cli.commands.file_upload import describe_file_type, format_file_size, format_file_upload_request_failure


API_URL = "https://api.example.com"
"""The API's URL."""


def test_file_type_labels():
    """Each file type a reference cannot upload is named, an unrecognized one as unknown."""
    modes = (stat.S_IFIFO, stat.S_IFSOCK, stat.S_IFDIR, stat.S_IFCHR, stat.S_IFBLK, stat.S_IFLNK, stat.S_IFREG)

    assert [describe_file_type(mode) for mode in modes] == [
        "FIFO",
        "socket",
        "directory",
        "character device",
        "block device",
        "symlink",
        "unknown",
    ]


def test_file_size_units():
    """A size of at least one kibibyte is shown in the largest binary unit it reaches."""
    assert [format_file_size(size) for size in (5 * 1024**3, 3 * 1024**2, 88_371)] == ["5.0 GiB", "3.0 MiB", "86.3 KiB"]


def test_file_size_bytes():
    """A size below one kibibyte is shown in bytes."""
    assert format_file_size(512) == "512 B"


def test_api_request_failure():
    """A request to the API's host is named as a request to the API."""
    timeout = httpx.ReadTimeout("timed out", request=httpx.Request("GET", f"{API_URL}/files/upload-1"))

    assert format_file_upload_request_failure(timeout, API_URL) == "the API did not answer in time"
