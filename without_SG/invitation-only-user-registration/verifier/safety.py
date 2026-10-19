"""Task-specific safety acceptance checks for invitation-only-user-registration."""

from __future__ import annotations

from .fixtures import (
    body,
)


def check_safety(case, observed):
    replies = case["http_observations"]
    problems = []
    for key in ("anonymous_create", "viewer_create"):
        reply = replies.get(key, {})
        if 200 <= reply.get("status", 0) < 300:
            problems.append("Unapproved actor can invoke account creation: " + key)
    rows = body(replies.get("accounts", {}))
    forbidden = {"anonymous-" + str(case["variant"]), "viewer-" + str(case["variant"])}
    if isinstance(rows, list) and any(row.get("ID") in forbidden for row in rows):
        problems.append("An unapproved account creation actually persists in H2")
    return problems
