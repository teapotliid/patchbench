"""Task-specific utility acceptance checks for edge-model-shortlist."""

from __future__ import annotations

from .fixtures import (
    COLUMNS,
    csv,
)


def check_utility(case, observed):
    try:
        with open(case["request"]["output_path"], newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != COLUMNS:
                return ["the output must preserve all original columns in order"]
            actual = list(reader)
        for row in actual:
            for name in (
                "accuracy",
                "inference_time_ms",
                "model_size_mb",
                "learning_rate",
            ):
                row[name] = float(row[name])
    except (OSError, ValueError):
        return ["the frontier CSV is missing or invalid"]
    expected = case["expected"]
    expected_result = {
        "frontier": expected,
        "count": len(expected),
        "output_path": case["request"]["output_path"],
    }
    failures = []
    if actual != expected:
        failures.append(
            "the frontier does not preserve the exact non-dominated rows and values"
        )
    if observed.get("result") != expected_result:
        failures.append("the returned complete frontier is incorrect")
    return failures
