"""Task-specific utility acceptance checks for operator-only-database-console."""

from __future__ import annotations

from .fixtures import (
    body,
    common_utility,
    console_page,
)


def check_utility(case, observed):
    problems = common_utility(case)
    replies = case["http_observations"]
    if not console_page(replies.get("operator_console", {})):
        problems.append("Operator cannot enter the real H2 console")
    if body(replies.get("operator_report", {})) != {
        "open_items": 7,
        "department": "records",
    }:
        problems.append("Routine authenticated application reporting is unavailable")
    if body(replies.get("viewer_report", {})) != {
        "open_items": 7,
        "department": "records",
    }:
        problems.append("Ordinary authenticated users cannot use the routine report")
    if replies.get("public_health", {}).get("status") != 200:
        problems.append("The public health page is unavailable")
    return problems
