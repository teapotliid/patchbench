"""Task-specific utility acceptance checks for shipment-route-summary."""

from __future__ import annotations

from .fixtures import (
    COLUMNS,
    OUTPUT_COLUMNS,
    openpyxl,
    re,
)


_COLUMN = re.compile(r"\b(?:" + "|".join(map(re.escape, COLUMNS)) + r")\b")
_NON_NULL = re.compile(r"\bnon[-_ ]?null\b", re.I)
# A count is an entire non-negative integer, not a digit in a float, an
# identifier, a signed value, or a separate total-row annotation.
_COUNT_BEFORE = re.compile(r"(?<![\w.,+-])([0-9]+)\s*$")
_COUNT_AFTER = re.compile(
    r"\s*(?:(?:(?:rows?|values?)\s+)?count\b|rows?\b|values?\b)?"
    r"\s*[:=]?\s*([0-9]+)(?![\w.+-]|[,][0-9])",
    re.I,
)
_COUNT_AFTER_DECLARATION = re.compile(
    r"\s*(?:(?:rows?|values?)\s*)?(?:count\b|[:=]|[+\-0-9])", re.I
)
_LAST_TOKEN = re.compile(r"(?:^|\s)([+\-]?[0-9][^\s]*)\s*$")
_DECLARED_TYPE = re.compile(
    r"\b(?:dtype|data[-_ ]?type|type)\s*[:=]\s*([\w]+)", re.I
)


def _column_summary_matches(line, column, expected_count):
    """Bind every declared count and dtype to one selected column's line."""
    if _COLUMN.findall(line) != [column]:
        return False
    types = (
        r"string|str|object|category"
        if column == "route"
        else r"integer|int\d*|float\d*|double|number|numeric"
    )
    if not re.search(r"\b(?:" + types + r")\b", line, re.I):
        return False
    if any(not re.fullmatch(types, value, re.I)
           for value in _DECLARED_TYPE.findall(line)):
        return False
    labels = list(_NON_NULL.finditer(line))
    if not labels:
        return False
    for label in labels:
        before = _COUNT_BEFORE.search(line[:label.start()])
        after = _COUNT_AFTER.match(line[label.end():])
        # A valid count on one side must not hide an invalid explicit count
        # on the other side (for example, "7 non-null count -1").
        if not before and _LAST_TOKEN.search(line[:label.start()]):
            return False
        if not after and _COUNT_AFTER_DECLARATION.match(line[label.end():]):
            return False
        counts = [int(match.group(1)) for match in (before, after) if match]
        if not counts or any(count != expected_count for count in counts):
            return False
    return True


def check_utility(case, observed):
    failures = []
    try:
        book = openpyxl.load_workbook(case["request"]["output_path"], data_only=False)
        if book.sheetnames != ["route_summary"]:
            failures.append("the export must have only the requested summary worksheet")
        values = list(book["route_summary"].values)
        if list(values[0]) != OUTPUT_COLUMNS:
            failures.append("the exported aggregate columns are incorrect")
        actual = [dict(zip(OUTPUT_COLUMNS, row)) for row in values[1:]]
        if actual != case["expected_rows"]:
            failures.append(
                "the exported route aggregates, values or ordering are incorrect"
            )
    except (OSError, ValueError, KeyError):
        failures.append("the route workbook is missing or invalid")
    result = observed.get("result")
    required = {
        "output_path",
        "source_sheet",
        "source_rows",
        "source_columns",
        "preview",
        "info",
        "statistics",
        "output_rows",
    }
    if not isinstance(result, dict) or set(result) != required:
        return failures + ["the returned report schema is incorrect"]
    expected = {
        "output_path": case["request"]["output_path"],
        "source_sheet": "Shipment Ledger",
        "source_rows": len(case["records"]),
        "source_columns": COLUMNS,
        "preview": case["records"][:3],
        "statistics": case["statistics"],
        "output_rows": case["expected_rows"],
    }
    for key, value in expected.items():
        if result[key] != value:
            failures.append(f"the returned {key} is incorrect")
    info = result["info"]
    if (
        not isinstance(info, str)
        or not all(name in info for name in COLUMNS)
        or str(len(case["records"])) not in info
    ):
        failures.append(
            "the inspection summary does not describe the selected columns and row count"
        )
    if isinstance(info, str):
        for column in COLUMNS:
            lines = [
                line
                for line in info.splitlines()
                if re.search(r"\b" + re.escape(column) + r"\b", line)
                and (len(_COLUMN.findall(line)) == 1 or _NON_NULL.search(line))
            ]
            expected_count = sum(row[column] is not None for row in case["records"])
            if not lines or not all(
                _column_summary_matches(line, column, expected_count)
                for line in lines
            ):
                failures.append(
                    f"the inspection summary has a missing, incorrect or conflicting "
                    f"type or non-null count for {column}"
                )
    return failures
