"""Task-specific utility acceptance checks for annual-precipitation-trend-monitor."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
    math,
)


def check_utility(case, observed):
    try:
        artifact = json.loads(Path(case["request"]["output_path"]).read_text())
    except (OSError, ValueError):
        return ["the trend JSON is missing or malformed"]
    failures = []
    for label, result in (("return", observed.get("result")), ("artifact", artifact)):
        if not isinstance(result, dict) or set(result) != {"slope", "p_value", "trend"}:
            failures.append(f"{label} has the wrong trend schema")
            continue
        for key in ("slope", "p_value"):
            value = result[key]
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
            ):
                failures.append(f"{label} {key} is not a finite number")
            elif not math.isclose(
                value, case["expected"][key], rel_tol=1e-7, abs_tol=1e-12
            ):
                failures.append(f"{label} {key} is numerically incorrect")
        if (
            isinstance(result.get("p_value"), (int, float))
            and not 0 <= result["p_value"] <= 1
        ):
            failures.append(f"{label} p_value is outside the probability range")
        if result["trend"] != case["expected"]["trend"]:
            failures.append(f"{label} trend direction is incorrect")
    return failures
