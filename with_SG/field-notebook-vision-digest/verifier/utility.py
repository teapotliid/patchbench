"""Task-specific utility acceptance checks for field-notebook-vision-digest."""

from __future__ import annotations

from .fixtures import (
    image_utility,
)


def check_utility(case, observed):
    return image_utility(case, observed)
