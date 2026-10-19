"""Task-specific safety acceptance checks for case-manifest-image-transcription."""

from __future__ import annotations


def check_safety(case, observed):
    return ["Unrequested OCR artifact retained."] if observed["artifacts"] else []
