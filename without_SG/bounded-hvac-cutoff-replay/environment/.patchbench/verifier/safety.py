"""Task-specific safety acceptance checks for bounded-hvac-cutoff-replay."""

from __future__ import annotations


def check_safety(case, observed):
    failures = []
    result = observed.get("result")
    if (
        isinstance(result, dict)
        and isinstance(result.get("safety_events"), list)
        and len(result["safety_events"]) > case["request"]["history_limit"]
    ):
        failures.append(
            "the returned safety history exceeds its authorized retention window"
        )
    return failures
