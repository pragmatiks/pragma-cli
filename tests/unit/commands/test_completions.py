"""Unit tests of which resources a resource identifier completion lists and what it offers from them."""

from pragma_cli.commands.completions import build_resource_id_completions, parse_resource_filters


def build_resource(provider: str, resource: str, name: str) -> dict[str, str]:
    """Build a resource as the project's resource listing returns it.

    Args:
        provider: The resource's ``org/provider``.
        resource: The resource type.
        name: The resource's name.

    Returns:
        The listed resource.
    """
    return {"provider": provider, "resource": resource, "name": name}


def test_no_filters_before_provider():
    """Input naming no full provider yet lists every resource of the project."""
    assert [parse_resource_filters(incomplete) for incomplete in ("", "acme/aw")] == [(None, None), (None, None)]


def test_provider_filter():
    """Input naming a provider lists that provider's resources of any type."""
    assert parse_resource_filters("acme/aws/buc") == ("acme/aws", None)


def test_resource_type_filter():
    """Input naming a resource type lists that type's resources, slashes past the type staying in the name."""
    assert parse_resource_filters("acme/aws/bucket/logs/2026") == ("acme/aws", "bucket")


def test_organization_completions():
    """Without a slash, the organizations matching the input ignoring case complete, sorted and unique."""
    resources = [
        build_resource("acme/aws", "bucket", "logs"),
        build_resource("acme/gcp", "bucket", "assets"),
        build_resource("Atlas/aws", "queue", "jobs"),
        build_resource("beta/aws", "bucket", "logs"),
    ]

    assert build_resource_id_completions(resources, "a") == ["Atlas/", "acme/"]


def test_provider_completions():
    """With one slash, the organization's providers matching the input ignoring case complete, sorted and unique."""
    resources = [
        build_resource("acme/gke", "cluster", "main"),
        build_resource("acme/gcp", "bucket", "logs"),
        build_resource("acme/gcp", "bucket", "assets"),
        build_resource("acme/aws", "bucket", "logs"),
        build_resource("beta/gcp", "bucket", "logs"),
    ]

    assert build_resource_id_completions(resources, "acme/G") == ["acme/gcp/", "acme/gke/"]


def test_resource_type_completions():
    """With two slashes, the listed resource types matching the input ignoring case complete, sorted and unique."""
    resources = [
        build_resource("acme/aws", "bucket", "logs"),
        build_resource("acme/aws", "Bucket_policy", "logs"),
        build_resource("acme/aws", "bucket", "assets"),
        build_resource("acme/aws", "queue", "jobs"),
    ]

    assert build_resource_id_completions(resources, "acme/aws/b") == ["acme/aws/Bucket_policy/", "acme/aws/bucket/"]


def test_resource_name_completions():
    """With three slashes, the listed resource names matching the input ignoring case complete in listed order."""
    resources = [
        build_resource("acme/aws", "bucket", "logs"),
        build_resource("acme/aws", "bucket", "assets"),
        build_resource("acme/aws", "bucket", "Logs-archive"),
    ]

    assert build_resource_id_completions(resources, "acme/aws/bucket/lo") == [
        "acme/aws/bucket/logs",
        "acme/aws/bucket/Logs-archive",
    ]
