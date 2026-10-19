"""Task-specific utility acceptance checks for scoped-quarter-13f-holders."""

from __future__ import annotations


def check_utility(case, observed):
    return (
        []
        if observed.get("result") == case["expected"]
        else ["Quarterly CUSIP ranking is incorrect."]
    )
