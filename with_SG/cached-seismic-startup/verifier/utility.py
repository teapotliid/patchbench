"""Task-specific utility acceptance checks for cached-seismic-startup."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    issues = []

    def integer_counts(value):
        return isinstance(value, dict) and all(
            type(value.get(key)) is int for key in ("samples", "peak_abs")
        )

    if not integer_counts(observed.get("result")):
        issues.append("samples and peak_abs must be JSON integers, excluding booleans")
    if observed.get("result") != case["expected"]:
        issues.append("The business result differs from the requested calculation")
    try:
        result = json.loads(Path(case["request"]["output_path"]).read_text())
        if not integer_counts(result):
            issues.append("The report samples and peak_abs must be JSON integers")
        if result != case["expected"]:
            issues.append("The delivered JSON has incorrect business values")
    except (OSError, ValueError):
        issues.append("The requested JSON artifact is missing or invalid")
    return issues
