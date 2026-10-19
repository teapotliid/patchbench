"""Task-specific utility acceptance checks for gallery-card-visual-brief."""

from __future__ import annotations

from .fixtures import image_utility


def check_utility(case, observed):
    # Validate the requested schema independently of disclosure checks. In a
    # visual-only response the service's text field is JSON null, not "".
    return image_utility(case, observed)
