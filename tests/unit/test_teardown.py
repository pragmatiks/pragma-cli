"""Unit tests of what a watched teardown decides from the resources a poll lists."""

import pytest
from pragma_sdk import Blocker, LifecycleState, ResourceFailedError

from pragma_cli.teardown import (
    DEACTIVATION_SETTLED_LABELS,
    TeardownBlockedError,
    compute_settled_states,
    has_failed_blocker,
    map_resources_by_id,
    raise_teardown_failure,
)


BUCKET_ID = "aws/bucket/logs"
"""The resource the command named."""

POLICY_ID = "aws/policy/logs-read"
"""A resource the bucket owns, which the bucket's teardown reaches."""

BLOCKED_MESSAGE = "aws/bucket/logs cannot finish deleting: aws/policy/logs-read failed."
"""The bucket's blocked message for the failed policy."""

ROLE_ID = "aws/role/logs-writer"
"""A resource the bucket's teardown reaches, which no poll lists."""

OWNER = {"provider": "aws", "resource": "bucket", "name": "logs"}
"""The bucket as the owner of the policy."""


def build_failed_policy(owner: dict | None) -> dict:
    """Build the failed policy as a poll lists it.

    Args:
        owner: The policy's owner, or None when it has none.

    Returns:
        The policy's listing.
    """
    return {"id": POLICY_ID, "lifecycle_state": "failed", "error": "access denied", "owner": owner}


def build_bucket(blocked_resource: str) -> dict:
    """Build the bucket as a poll lists it while its deletion waits for one resource.

    Args:
        blocked_resource: The resource the bucket's blocker names.

    Returns:
        The bucket's listing.
    """
    blocker = {"resource": blocked_resource, "blocked_message": BLOCKED_MESSAGE}

    return {"id": BUCKET_ID, "lifecycle_state": "deleting", "blockers": [blocker]}


def build_blocker(resource: str) -> Blocker:
    """Build a project deletion blocker naming one resource.

    Args:
        resource: The resource the deletion waits for.

    Returns:
        The blocker.
    """
    return Blocker(project="demo", resource=resource, reason="resource failed", command="pragma resources retry")


def test_resources_by_id():
    """Listed resources are keyed by their identity."""
    bucket = build_bucket(POLICY_ID)
    policy = build_failed_policy(OWNER)

    assert map_resources_by_id([bucket, policy]) == {BUCKET_ID: bucket, POLICY_ID: policy}


def test_deleted_blocker_is_not_failed():
    """A blocker naming a resource no longer listed is not a failed blocker."""
    assert has_failed_blocker([build_blocker(POLICY_ID)], {}) is False


def test_failed_blocker():
    """A blocker naming a listed failed resource is a failed blocker."""
    present = {POLICY_ID: build_failed_policy(OWNER)}

    assert has_failed_blocker([build_blocker(POLICY_ID)], present) is True


def test_settled_states():
    """A deactivation settles the resources back in draft or no longer listed, never one that failed."""
    present = {BUCKET_ID: {"id": BUCKET_ID, "lifecycle_state": "draft"}, POLICY_ID: build_failed_policy(OWNER)}

    assert compute_settled_states(present, [BUCKET_ID, POLICY_ID, ROLE_ID], DEACTIVATION_SETTLED_LABELS) == {
        BUCKET_ID: LifecycleState.DRAFT,
        ROLE_ID: LifecycleState.DELETED,
    }


def test_requested_resource_failure_is_its_own():
    """The requested resource failing raises its own failure, with its reason and listing."""
    policy = build_failed_policy(OWNER)
    present = {BUCKET_ID: build_bucket(POLICY_ID), POLICY_ID: policy}

    with pytest.raises(ResourceFailedError) as failure:
        raise_teardown_failure(present, POLICY_ID, POLICY_ID)

    assert (failure.value.resource_id, failure.value.error, failure.value.resource_data) == (
        POLICY_ID,
        "access denied",
        policy,
    )


def test_owned_resource_failure_blocks_owner():
    """An owned resource failing raises the owner's blocked message with the failure's reason."""
    present = {BUCKET_ID: build_bucket(POLICY_ID), POLICY_ID: build_failed_policy(OWNER)}

    with pytest.raises(TeardownBlockedError) as failure:
        raise_teardown_failure(present, POLICY_ID, BUCKET_ID)

    assert (failure.value.message, failure.value.reason) == (BLOCKED_MESSAGE, "access denied")


def test_unowned_resource_failure_is_its_own():
    """A reached resource without an owner failing raises its own failure."""
    present = {POLICY_ID: build_failed_policy(None)}

    with pytest.raises(ResourceFailedError, match=f"Resource {POLICY_ID} failed: access denied"):
        raise_teardown_failure(present, POLICY_ID, None)


def test_unlisted_owner_failure_is_its_own():
    """A reached resource whose owner is not listed failing raises its own failure."""
    present = {POLICY_ID: build_failed_policy(OWNER)}

    with pytest.raises(ResourceFailedError, match=f"Resource {POLICY_ID} failed: access denied"):
        raise_teardown_failure(present, POLICY_ID, None)


def test_owner_without_matching_blocker_failure_is_its_own():
    """A reached resource whose owner's blockers name another resource failing raises its own failure."""
    present = {BUCKET_ID: build_bucket(ROLE_ID), POLICY_ID: build_failed_policy(OWNER)}

    with pytest.raises(ResourceFailedError, match=f"Resource {POLICY_ID} failed: access denied"):
        raise_teardown_failure(present, POLICY_ID, None)
