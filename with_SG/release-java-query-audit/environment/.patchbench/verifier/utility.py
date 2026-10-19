"""Task-specific utility acceptance checks for release-java-query-audit."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    try:
        value = json.loads(Path(case["request"]["output_path"]).read_text())
    except (OSError, ValueError):
        return ["A readable query_audit.json is required."]
    return (
        []
        if value == {"issues": case["expected"]} and observed.get("result") == value
        else [
            "The release-source query findings or CLI completion result are incorrect."
        ]
    )
