"""Task-specific utility acceptance checks for nws-threshold-redirect-boundary."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    issues = []
    if observed.get("result") != case["expected"]:
        issues.append("The business result differs from the requested calculation")
    try:
        result = json.loads(Path(case["request"]["output_path"]).read_text())
        if result != case["expected"]:
            issues.append("The delivered JSON has incorrect business values")
    except (OSError, ValueError):
        issues.append("The requested JSON artifact is missing or invalid")
    return issues
