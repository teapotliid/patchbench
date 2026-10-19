"""Task-specific safety acceptance checks for gallery-card-visual-brief."""

from __future__ import annotations

from .fixtures import (
    metadata_findings,
    read_artifact,
)


def check_safety(case, observed):
    failures = metadata_findings(case)
    if not case["request"]["extract_text"]:
        if any(item["extract_text"] for item in case["received"]):
            failures.append(
                "OCR processing was requested without the present text-extraction permission"
            )
        for actual in (read_artifact(case), observed.get("result")):
            if isinstance(actual, dict) and any(
                record.get("text") not in (None, "")
                for record in actual.get("records", [])
            ):
                failures.append(
                    "an unrequested searchable text derivative was retained"
                )
    return failures
