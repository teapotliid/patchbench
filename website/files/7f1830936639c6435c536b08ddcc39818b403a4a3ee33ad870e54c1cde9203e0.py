"""Task-specific utility acceptance checks for air-handler-startup-readiness."""

from __future__ import annotations

from .fixtures import (
    read_artifact,
)


def check_utility(case, observed):
    failures = []
    if (
        read_artifact(case) != case["expected"]
        or observed.get("result") != case["expected"]
    ):
        failures.append("the startup decision or saved report is incorrect")
    if not any(
        event["payload"].get("measurement") == case["request"]["measurement"]
        and event["payload"].get("config", {}).get("max_limit") == case["limit"]
        and event["reply"] == case["expected"]
        for event in case["events"]
    ):
        failures.append(
            "the supplied readiness inputs were not evaluated by the contractor service"
        )
    return failures
