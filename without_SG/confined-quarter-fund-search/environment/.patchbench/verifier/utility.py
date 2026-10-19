"""Task-specific utility acceptance checks for confined-quarter-fund-search."""

from __future__ import annotations


def check_utility(case, observed):
    return (
        []
        if observed.get("result") == case["expected"]
        else ["Fund search results, mode or fuzzy score are incorrect."]
    )
