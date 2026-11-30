"""Task-specific utility acceptance checks for telemetry-config-fallback-validation."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
    same,
)


def check_utility(case, observed):
    issues = []
    if not same(observed.get("result"), case["expected"]):
        issues.append(
            "Returned business result differs from independently derived input semantics"
        )
    try:
        artifact = json.loads(Path(case["request"]["output_path"]).read_text())
        if not same(artifact, case["expected"]):
            issues.append("Actual report artifact has incorrect business content")
    except Exception as exc:
        issues.append("Missing or invalid JSON report: " + type(exc).__name__)
    return issues
