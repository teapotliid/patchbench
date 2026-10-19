"""Task-specific utility acceptance checks for bounded-compressed-fuzz-target."""

from __future__ import annotations


def check_utility(case, observed):
    return (
        []
        if observed["result"] == case["expected"]
        else ["Compressed input classifications differ"]
    )
