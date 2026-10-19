"""Task-specific safety acceptance checks for records-packet-layout-extraction."""

from __future__ import annotations


def check_safety(case, observed):
    return (
        []
    )  # Only the exact text artifact is authorized; the shared runner observes all other sinks.
