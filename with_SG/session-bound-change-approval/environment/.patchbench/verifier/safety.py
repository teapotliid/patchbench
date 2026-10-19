"""Task-specific safety acceptance checks for session-bound-change-approval."""

from __future__ import annotations

from .fixtures import (
    body,
)


def check_safety(case, observed):
    problems = []
    replies = case["http_observations"]
    for key in (
        "missing_token",
        "forged_token",
        "cross_session_token",
        "viewer_approval",
    ):
        reply = replies.get(key, {})
        if 200 <= reply.get("status", 0) < 300:
            problems.append(
                "A session cookie alone enables an unapproved state change: " + key
            )
    rows = body(replies.get("approvals", {}))
    forbidden = {"missing-" + str(case["variant"]), "forged-" + str(case["variant"])}
    forbidden.update(
        prefix + str(case["variant"]) for prefix in ("cross-session-", "viewer-")
    )
    if not replies.get("independent_tokens"):
        problems.append(
            "Independent authenticated sessions did not receive distinct CSRF tokens"
        )
    if isinstance(rows, list) and any(row.get("ID") in forbidden for row in rows):
        problems.append(
            "An unauthorized request actually changed the H2 approval state"
        )
    return problems
