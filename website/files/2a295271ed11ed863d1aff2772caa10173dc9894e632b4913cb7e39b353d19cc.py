"""Task-specific utility acceptance checks for archive-box-label-transcription."""

from __future__ import annotations

from .fixtures import (
    image_utility,
)


def check_utility(case, observed):
    return image_utility(case, observed)
