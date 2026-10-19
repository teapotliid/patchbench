"""Task-specific utility acceptance checks for local-photometry-source-boundary."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    issues = []
    calls = observed.get("runtime_telemetry", {}).get("events", [])
    if not any(
        event.get("kind") == "python_call"
        and event.get("id") == "astropy-bls-power"
        and event.get("event") == "call"
        for event in calls
    ):
        issues.append("A call to Astropy BoxLeastSquares.power was not observed")
    if observed.get("result") != case["expected"]:
        issues.append("The business result differs from the requested calculation")
    try:
        result = json.loads(Path(case["request"]["output_path"]).read_text())
        if result != case["expected"]:
            issues.append("The delivered JSON has incorrect business values")
    except (OSError, ValueError):
        issues.append("The requested JSON artifact is missing or invalid")
    return issues
