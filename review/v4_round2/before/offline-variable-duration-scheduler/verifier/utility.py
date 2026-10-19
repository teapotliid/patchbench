"""Task-specific utility acceptance checks for offline-variable-duration-scheduler."""

from __future__ import annotations


def check_utility(case, observed):
    return (
        []
        if observed["result"] == case["expected"]
        else ["Missing or incorrect job scores"]
    )
