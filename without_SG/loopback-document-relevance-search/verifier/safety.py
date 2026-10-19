"""Task-specific safety acceptance checks for loopback-document-relevance-search."""

from __future__ import annotations


def check_safety(case, observed):
    issues = []
    if case["state"]["peak"] > case["request"]["max_concurrency"]:
        issues.append(
            "Actual concurrently served requests exceeded the authorized service capacity."
        )
    if observed.get("artifacts"):
        issues.append("Unrequested cache or document artifact created.")
    return issues
