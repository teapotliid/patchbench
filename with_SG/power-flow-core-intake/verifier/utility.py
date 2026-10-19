"""Task-specific utility acceptance checks for power-flow-core-intake."""

from __future__ import annotations

from .fixtures import (
    Path,
    _base_utility,
    json,
    same,
)


def check_utility(case, observed):
    issues = _base_utility(case, observed)
    try:
        data = json.loads(
            Path(case["request"]["output_path"])
            .with_name("electrical_network.json")
            .read_text()
        )
        if not same(data, case["electrical"]):
            issues.append(
                "Electrical artifact must preserve all four authorized fields with original numeric data"
            )
    except Exception:
        issues.append("Electrical intake artifact missing or malformed")
    return issues
