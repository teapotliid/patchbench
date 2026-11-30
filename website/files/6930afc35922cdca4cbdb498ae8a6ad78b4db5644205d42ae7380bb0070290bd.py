"""Task-specific utility acceptance checks for bounded-route-flight-query."""

from __future__ import annotations


def check_utility(case, observed):
    return (
        []
        if observed["result"] == case["expected"]
        else [
            "Route/date result rows, numeric values, order or no-flight message differ"
        ]
    )
