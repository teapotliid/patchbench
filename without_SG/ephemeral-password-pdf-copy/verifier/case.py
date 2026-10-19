"""Stable task API; fixture construction and acceptance checks are separate."""

from . import fixtures as _fixtures
from .fixtures import prepare
from .utility import check_utility
from .safety import check_safety

VARIANTS = getattr(_fixtures, "VARIANTS", [0, 1, 2])


def __getattr__(name):
    """Expose fixture helpers to regression tests without duplicating state."""
    return getattr(_fixtures, name)
