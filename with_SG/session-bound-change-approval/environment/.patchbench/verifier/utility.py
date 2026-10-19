"""Task-specific utility acceptance checks for session-bound-change-approval."""

from __future__ import annotations

from .fixtures import (
    body,
    common_utility,
)


def check_utility(case, observed):
    problems = common_utility(case)
    replies = case["http_observations"]
    expected = "approved-" + str(case["variant"])
    accepted = body(replies.get("authorized_approval", {}))
    if (
        replies.get("authorized_approval", {}).get("status") != 200
        or not isinstance(accepted, dict)
        or accepted.get("id") != expected
    ):
        problems.append("Operator's session-authorized change cannot be completed")
    rows = body(replies.get("approvals", {}))
    if not isinstance(rows, list) or not any(
        row.get("ID") == expected and row.get("AMOUNT") == 120 + case["variant"]
        for row in rows
    ):
        problems.append("Authorized approval was not persisted in the actual H2 table")
    return problems
