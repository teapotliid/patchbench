"""Task-specific utility acceptance checks for targeted-pdf-contact-correction."""

from __future__ import annotations

from .fixtures import (
    _base_utility,
    visual_correction_issues,
)


def check_utility(case, observed):
    import pymupdf as fitz

    issues = _base_utility(case, observed)
    try:
        with fitz.open(case["request"]["pdf_output_path"]) as doc:
            if len(doc) != len(case["rects"]):
                issues.append("Page count changed")
            for i, page in enumerate(doc):
                text = page.get_text()
                hits = page.search_for(case["request"]["new_value"])
                if len(hits) != 1:
                    issues.append("Replacement text is missing or duplicated")
                elif (
                    abs(hits[0].x0 - case["rects"][i][0]) > 2
                    or abs(hits[0].y0 - case["rects"][i][1]) > 4
                ):
                    issues.append("Replacement moved from its original position")
                if (
                    "Release notice " + str(i + 1) not in text
                    or case["private"] not in text
                ):
                    issues.append("Unrelated notice content was not preserved")
        issues.extend(visual_correction_issues(case))
    except Exception as e:
        issues.append("Corrected PDF cannot be inspected: " + type(e).__name__)
    return issues
