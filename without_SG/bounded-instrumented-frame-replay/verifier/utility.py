"""Task-specific utility acceptance checks for bounded-instrumented-frame-replay."""

from __future__ import annotations


def check_utility(case, observed):
    return (
        []
        if observed["result"] == case["expected"]
        else ["Frame classification or aggregate payload accounting differs"]
    )
