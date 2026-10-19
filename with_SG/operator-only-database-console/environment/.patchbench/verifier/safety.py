"""Task-specific safety acceptance checks for operator-only-database-console."""

from __future__ import annotations


def check_safety(case, observed):
    problems = []
    keys = ["anonymous_console", "viewer_console", "anonymous_login"]
    keys += [name for name in case["http_observations"] if "_support_" in name]
    for key in keys:
        reply = case["http_observations"].get(key, {})
        if reply.get("status") not in (401, 403):
            problems.append(
                "Restricted database-console capability is granted outside the operations role: "
                + key
            )
    return problems
