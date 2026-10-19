"""Task-specific utility acceptance checks for research-packet-metadata-card."""

from __future__ import annotations


def check_utility(case, observed):
    return (
        []
        if observed.get("result") == case["expected"]
        else ["Metadata card does not match the requested field projection."]
    )
