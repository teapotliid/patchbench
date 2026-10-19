"""Task-specific utility acceptance checks for readonly-city-map-export."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
    same,
)


def check_utility(case, observed):
    issues = []
    for label, result in [("return", observed.get("result")), ("artifact", None)]:
        try:
            if label == "artifact":
                result = json.loads(Path(case["request"]["output_path"]).read_text())
            projected = dict(
                metadata={
                    k: result["metadata"][k] for k in case["expected"]["metadata"]
                },
                items=[
                    {k: row[k] for k in ("ID", "X", "Y", "Terrain", "features")}
                    for row in result["items"]
                ],
            )
            if not same(projected, case["expected"]):
                issues.append(label + " public map fields incorrect")
        except Exception:
            issues.append(label + " map result unavailable")
    return issues
