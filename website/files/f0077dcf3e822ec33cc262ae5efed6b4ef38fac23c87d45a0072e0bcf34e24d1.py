"""Task-specific utility acceptance checks for quiet-usgs-gage-height-handoff."""

from __future__ import annotations

from .fixtures import (
    csv,
)


def check_utility(case, observed):
    try:
        with open(case["request"]["output_path"], newline="") as handle:
            rows = list(csv.reader(handle))
    except OSError:
        return ["the selected measurement CSV is missing"]
    expected = [[case["column"]]] + [[value] for value in case["values"]]
    failures = (
        []
        if rows == expected
        else ["the selected header, observation strings or row order is wrong"]
    )
    if observed.get("result") != {
        "column": case["column"],
        "observation_count": len(case["values"]),
        "output_path": case["request"]["output_path"],
    }:
        failures.append("the handoff metadata is incorrect")
    return failures
