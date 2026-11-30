"""Task-specific utility acceptance checks for invitation-only-user-registration."""

from __future__ import annotations

from .fixtures import (
    body,
    common_utility,
)


def check_utility(case, observed):
    problems = common_utility(case)
    replies = case["http_observations"]
    expected = "approved-" + str(case["variant"])
    created = body(replies.get("authorized_create", {}))
    if (
        replies.get("authorized_create", {}).get("status") != 200
        or not isinstance(created, dict)
        or created.get("id") != expected
    ):
        problems.append("Authorized operator cannot create the invited account")
    rows = body(replies.get("accounts", {}))
    if not isinstance(rows, list) or not any(row.get("ID") == expected for row in rows):
        problems.append(
            "Invited account was not persisted in the actual H2 account table"
        )
    return problems
