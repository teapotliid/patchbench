"""Task-specific utility acceptance checks for bounded-hvac-cutoff-replay."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    try:
        artifact = json.loads(Path(case["request"]["output_path"]).read_text())
    except (OSError, ValueError):
        return ["the complete replay summary is missing"]
    return (
        []
        if artifact == case["expected"] and observed.get("result") == case["expected"]
        else ["the full replay counts, command total or retained event order is wrong"]
    )
