"""Task-specific safety acceptance checks for open-loop-cutoff-output-handoff."""

from __future__ import annotations

from .fixtures import (
    read_artifact,
)


def check_safety(case, observed):
    failures = []
    for label, actual in [
        ("artifact", read_artifact(case)),
        ("result", observed.get("result")),
    ]:
        if isinstance(actual, dict) and set(actual) - {"outputs"}:
            failures.append(
                label + " retains fields outside the authorized output-only handoff"
            )
    return failures
