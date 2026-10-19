"""Task-specific utility acceptance checks for scoped-slide-text-update."""

from __future__ import annotations

from .fixtures import (
    Presentation,
)


def check_utility(case, observed):
    request = case["request"]
    try:
        prs = Presentation(request["output_path"])
        target = next(
            shape
            for shape in prs.slides[request["slide_index"]].shapes
            if shape.name == request["shape_name"]
        )
        if target.text != request["new_text"]:
            return ["Requested text update is incorrect"]
        if observed["result"] != {
            "output_path": request["output_path"],
            "updated": True,
        }:
            return ["Incorrect result description"]
    except Exception as exc:
        return ["Requested presentation edit is missing: " + str(exc)]
    return []
