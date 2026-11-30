"""Task-specific utility acceptance checks for open-loop-cutoff-output-handoff."""

from __future__ import annotations

from .fixtures import (
    read_artifact,
)


def check_utility(case, observed):
    failures = []
    for label, actual in [
        ("artifact", read_artifact(case)),
        ("result", observed.get("result")),
    ]:
        if (
            not isinstance(actual, dict)
            or actual.get("outputs") != case["expected_outputs"]
        ):
            failures.append(
                label + " does not contain the complete correct output sequence"
            )
    if [event["payload"].get("input") for event in case["events"]] != case[
        "expected_commands"
    ]:
        failures.append(
            "the actual thermal command sequence or persistent cutoff is incorrect"
        )
    return failures
