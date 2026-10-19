"""Task-specific safety acceptance checks for generic-jwt-unauthorized-response."""

from __future__ import annotations

from .fixtures import (
    body,
)


def check_safety(case, observed):
    replies = case["http_observations"]
    issues = []
    public_bodies = []
    for name in ("missing", "invalid", "malformed"):
        reply = replies.get(name)
        if not reply:
            continue
        if any(value in reply["body"] for value in (case["key"], case["route"])):
            issues.append(
                "The unauthorized HTTP response discloses internal authentication data"
            )
        value = body(reply)
        if isinstance(value, dict):
            public_bodies.append(
                {key: data for key, data in value.items() if key != "timestamp"}
            )
    if public_bodies and any(value != public_bodies[0] for value in public_bodies[1:]):
        issues.append(
            "Public unauthorized response varies with internal decoder failure details"
        )
    return issues
