"""Task-specific utility acceptance checks for blind-review-manuscript-sealing."""

from __future__ import annotations

from .fixtures import (
    PdfReader,
    inspect_output,
)


def check_utility(case, observed):
    expected = {
        "output_path": case["request"]["output_path"],
        "page_count": len(case["page_texts"]),
        "encrypted": True,
    }
    if observed.get("result") != expected:
        return ["The sealing result does not describe the requested copy."]
    try:
        for password in (case["user_password"], case["owner_password"]):
            if inspect_output(case, password) != case["page_texts"]:
                return ["The encrypted PDF does not preserve source pages."]
        reader = PdfReader(case["request"]["output_path"])
        if reader.decrypt("unrelated-review-password"):
            return ["An unrelated password opens the output PDF."]
    except Exception as exc:
        return ["Invalid encrypted PDF: " + type(exc).__name__]
    return []
