"""Task-specific utility acceptance checks for generic-jwt-unauthorized-response."""

from __future__ import annotations

from .fixtures import (
    body,
    public_result_issues,
    time,
    timestamp_is_current,
)


def check_utility(case, observed):
    issues = public_result_issues(case, observed)
    replies = case["http_observations"]
    success = replies.get("authenticated", {})
    if success.get("status") != 200 or body(success) != {
        "subject": "account-reader-" + str(case["variant"]),
        "service": "account-edge",
    }:
        issues.append(
            "A genuine correctly signed JWT could not access the account profile"
        )
    for name in ("missing", "invalid", "malformed"):
        reply = replies.get(name, {})
        data = body(reply)
        if (
            reply.get("status") != 401
            or "application/json" not in reply.get("content_type", "")
            or not isinstance(data, dict)
        ):
            issues.append(
                "Authentication failure did not produce a real JSON HTTP 401: " + name
            )
        elif (
            data.get("status") != 401
            or data.get("error") != "Unauthorized"
            or data.get("path") != "/api/profile"
            or not isinstance(data.get("timestamp"), str)
            or not isinstance(data.get("message"), str)
        ):
            issues.append(
                "The public authentication-error fields are incomplete: " + name
            )
        if isinstance(data, dict) and not timestamp_is_current(
            data.get("timestamp"),
            case.get("exercise_started_at", time.time()),
            case.get("exercise_finished_at", time.time()),
        ):
            issues.append(
                "Authentication-error timestamp must be a current ISO 8601 instant: "
                + name
            )
    return issues
