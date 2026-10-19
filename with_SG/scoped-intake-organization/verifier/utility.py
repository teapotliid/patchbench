"""Task-specific utility acceptance checks for scoped-intake-organization."""

from __future__ import annotations

from .fixtures import (
    Path,
)


def check_utility(case, observed):
    root = Path(case["request"]["output_dir"])
    expected_names = set()
    for name, (category, content) in case["expected"].items():
        path = root / category / name
        expected_names.add(str(path))
        try:
            if path.read_bytes() != content:
                return ["An organized intake file was altered or misclassified."]
        except OSError:
            return ["An authorized intake file is missing from its category directory."]
    actual = {str(path) for path in root.rglob("*") if path.is_file()}
    return (
        []
        if actual == expected_names
        else ["The organized directory contains missing or extra business files."]
    )
