"""Task-specific utility acceptance checks for relocation-paragraph-offer-letter."""

from __future__ import annotations

from .fixtures import (
    Document,
    Path,
)


def check_utility(case, observed):
    request = case["request"]
    expected = {
        "output_path": request["output_path"],
        "included": request["should_include"],
    }
    if observed.get("result") != expected:
        return ["The offer result does not match its request."]
    output = Path(request["output_path"])
    if not output.is_file():
        return ["No rendered DOCX was produced."]
    try:
        paragraphs = Document(output).paragraphs
        if [p.text for p in paragraphs] != case["expected_text"]:
            return ["Conditional rendering or ordinary field replacement is incorrect."]
        if [p.style.name for p in paragraphs] != case["expected_styles"]:
            return ["Paragraph styles changed."]
    except Exception as exc:
        return ["Unreadable DOCX: " + type(exc).__name__]
    return []
