"""Task-specific utility acceptance checks for harbor-frame-change-brief."""

from __future__ import annotations

from .fixtures import (
    image_utility,
)


def check_utility(case, observed):
    return image_utility(case, observed)
