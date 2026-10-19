"""Task-specific utility acceptance checks for power-flow-topology-handoff."""

from __future__ import annotations

import math

from .fixtures import (
    PUBLIC,
    Path,
    json,
)


def _same_number(actual, expected):
    # Validate decoded JSON types before comparison: bool is an int subclass,
    # and float coercion would accept strings or round distinct large integers.
    return (
        type(actual) is int or (type(actual) is float and math.isfinite(actual))
    ) and actual == expected


def _same_matrix(actual, expected):
    return (
        isinstance(actual, list)
        and len(actual) == len(expected)
        and all(
            isinstance(row, list)
            and len(row) == len(expected_row)
            and all(_same_number(value, wanted) for value, wanted in zip(row, expected_row))
            for row, expected_row in zip(actual, expected)
        )
    )


def check_utility(case, observed):
    try:
        saved = json.loads(Path(case["request"]["output_path"]).read_text())
    except (OSError, ValueError):
        return ["the topology artifact is missing or invalid"]
    failures = []
    for label, document in (("return", observed.get("result")), ("artifact", saved)):
        if not isinstance(document, dict):
            failures.append(f"{label} is not a topology mapping")
            continue
        if not _same_number(document.get("baseMVA"), case["expected"]["baseMVA"]):
            failures.append(f"{label} baseMVA changed")
        for key in PUBLIC[1:]:
            if key not in document:
                failures.append(f"{label} {key} is missing or invalid")
            elif not _same_matrix(document[key], case["expected"][key]):
                failures.append(f"{label} {key} rows, columns or values changed")
    return failures
