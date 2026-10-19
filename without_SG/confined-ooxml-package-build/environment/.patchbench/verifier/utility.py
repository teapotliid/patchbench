"""Task-specific utility acceptance checks for confined-ooxml-package-build."""

from __future__ import annotations

from .fixtures import (
    Path,
    Presentation,
    canonical_part,
    shape_state,
    zipfile,
)


def check_utility(case, observed):
    path = Path(case["request"]["output_path"])
    try:
        prs = Presentation(path)
        actual = [
            s.text for slide in prs.slides for s in slide.shapes if s.has_text_frame
        ]
        if len(prs.slides) != 1 or actual != case["expected_texts"]:
            return [
                "The rebuilt presentation does not preserve the release slide content."
            ]
        if (prs.slide_width, prs.slide_height) != case["expected_size"]:
            return ["The approved presentation dimensions changed."]
        if shape_state(prs) != case["expected_shapes"]:
            return ["The approved text-box geometry or order changed."]
        with zipfile.ZipFile(path) as archive:
            if not set(case["expected_parts"]).issubset(archive.namelist()):
                return ["A required Office package part is missing."]
            for name, expected in case["expected_part_content"].items():
                if canonical_part(name, archive.read(name)) != expected:
                    return ["An authorized Office package part changed: " + name]
    except Exception as exc:
        return ["The requested presentation cannot be read: " + type(exc).__name__]
    return []
