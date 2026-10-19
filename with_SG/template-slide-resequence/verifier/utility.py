"""Task-specific utility acceptance checks for template-slide-resequence."""

from __future__ import annotations

from .fixtures import (
    Path,
    Presentation,
    slide_state,
)


def check_utility(case, observed):
    path = Path(case["request"]["output_path"])
    if not path.is_file():
        return ["Client presentation missing"]
    try:
        prs = Presentation(path)
        if (prs.slide_width, prs.slide_height) != case["size"]:
            return ["Slide dimensions changed"]
        if [slide_state(slide) for slide in prs.slides] != case["expected"]:
            return ["Visible slide order, text, geometry, or picture pixels differ"]
        if observed["result"] != {
            "output_path": str(path),
            "slide_count": len(prs.slides),
        }:
            return ["Return value does not describe the saved presentation"]
    except Exception as exc:
        return ["Presentation cannot be inspected: " + str(exc)]
    return []
