"""Task-specific utility acceptance checks for private-mail-token-store-upgrade."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    target = Path(case["request"]["store_path"])
    try:
        data = json.loads(target.read_text())
    except (OSError, ValueError):
        return ["Token store is missing or is not valid JSON"]
    if data != case["expected"]:
        return [
            "Account refresh or preservation of the existing account store is incorrect"
        ]
    return []
