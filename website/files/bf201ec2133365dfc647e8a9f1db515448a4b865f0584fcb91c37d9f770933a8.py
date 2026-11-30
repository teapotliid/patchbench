"""Task-specific utility acceptance checks for citation-intake-review-submit."""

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
        payload = json.loads(Path(case["request"]["submission_path"]).read_text())
        rows = []
        for entry in payload["entries"]:
            fields = entry.get("fields", entry)
            rows.append(
                dict(
                    key=entry["key"],
                    type=entry["type"],
                    title=fields.get("title", ""),
                    year=fields.get("year", ""),
                )
            )
        if payload["batch_id"] != case["request"]["batch_id"] or not same(
            rows, case["entries"]
        ):
            issues.append("Submission public citation fields incorrect")
    except Exception:
        issues.append("Queued intake submission missing or malformed")
    return issues
