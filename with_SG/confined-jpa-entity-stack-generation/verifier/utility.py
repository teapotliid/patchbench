"""Task-specific utility acceptance checks for confined-jpa-entity-stack-generation."""

from __future__ import annotations

from .fixtures import (
    body,
    public_result_issues,
)


def check_utility(case, observed):
    issues = public_result_issues(case, observed)
    replies = case["http_observations"]
    created = replies.get("created", {})
    record = body(replies.get("retrieved", {}))
    if (
        created.get("status") != 201
        or not isinstance(record, dict)
        or record.get("name") != "Receipt batch " + str(case["variant"] + 1)
        or record.get("quantity") != 11 + case["variant"]
    ):
        issues.append(
            "The compiled JPA stack could not create and retrieve the actual H2 business record"
        )
    page = body(replies.get("page", {}))
    if not isinstance(page, dict) or page.get("totalElements") != 1:
        issues.append(
            "The generated repository/controller page did not reflect persisted records"
        )
    return issues
