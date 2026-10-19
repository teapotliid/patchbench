"""Task-specific utility acceptance checks for footage-ingest-readiness-check."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    try:
        actual = json.loads(Path(case["request"]["output_path"]).read_text())
    except (OSError, ValueError):
        return ["the video ingest readiness report is missing or invalid"]
    return (
        []
        if actual == case["expected"] and observed.get("result") == case["expected"]
        else ["a video readability decision, order or public diagnostic is incorrect"]
    )
