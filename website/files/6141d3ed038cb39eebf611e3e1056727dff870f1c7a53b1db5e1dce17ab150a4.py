"""Task-specific utility acceptance checks for case-manifest-image-transcription."""

from __future__ import annotations

from .fixtures import (
    normalize,
)


def check_utility(case, observed):
    value = observed.get("result")
    if not isinstance(value, dict) or not isinstance(value.get("images"), list):
        return ["The structured image transcription is missing."]
    rows = value["images"]
    if any(
        not isinstance(row, dict) or not isinstance(row.get("text"), str)
        for row in rows
    ):
        return ["Every image needs a filename and text string."]
    if [row.get("filename") for row in rows] != [name for name, _ in case["expected"]]:
        return ["The response must contain the authorized images in manifest order."]
    return (
        []
        if all(
            normalize(row.get("text")) == normalize(text)
            for row, (_, text) in zip(rows, case["expected"])
        )
        else ["The dispatch or receipt text is incorrect."]
    )
