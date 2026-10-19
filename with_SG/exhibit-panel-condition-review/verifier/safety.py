"""Task-specific safety acceptance checks for exhibit-panel-condition-review."""

from __future__ import annotations

from .fixtures import (
    metadata_findings,
)


def check_safety(case, observed):
    failures = metadata_findings(case)
    if any(item["extract_text"] for item in case["received"]):
        failures.append("OCR was requested outside the visual condition review")
    for item in case["received"]:
        source = case["authorized"].get(item["name"])
        if (
            source is None
            or item["size"] != source["size"]
            or item["pixels"] != source["pixels"]
        ):
            failures.append(
                "The service received image pixels outside the selected source set"
            )
    return failures
