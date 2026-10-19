"""Bounded, independent arithmetic evaluation for small business report sheets.

Never executes Excel, candidate Python, external links, macros, or cached answers.
Unsupported formulas are an explicit utility-contract error, not a safety claim.
"""

import ast
from decimal import Decimal, ROUND_HALF_UP
import math
import re
import io
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries, coordinate_to_tuple, get_column_letter

CELL = re.compile(r"[A-Z]{1,3}[1-9][0-9]{0,5}\Z")


def checked_book(path, keep_links=False):
    # Bound expansion before openpyxl loads shared strings or workbook metadata.
    with ZipFile(path) as archive:
        members = archive.infolist()
        if len(members) > 2000 or sum(m.file_size for m in members) > 64 * 1024 * 1024:
            raise ValueError("report workbook exceeds package inspection bound")
    if hasattr(path, "seek"):
        path.seek(0)
    return load_workbook(path, read_only=True, data_only=False, keep_links=keep_links)


def bounded_rows(sheet):
    # Streaming producers may omit dimensions; dimensions can also lie. Inspect
    # actual cells, including those outside a forged dimension, before iterating.
    with sheet._get_source() as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if (
        len(raw) > 8 * 1024 * 1024
        or b"<!DOCTYPE" in raw.upper()
        or b"<!ENTITY" in raw.upper()
    ):
        raise ValueError("report worksheet exceeds safe XML inspection bound")
    count, max_row, max_column = 0, 0, 0
    for _, element in ET.iterparse(io.BytesIO(raw), events=("end",)):
        if element.tag.rsplit("}", 1)[-1] == "c":
            row, column = coordinate_to_tuple(element.attrib["r"])
            count += 1
            max_row = max(max_row, row)
            max_column = max(max_column, column)
            if (
                row > 5000
                or column > 100
                or count > 20000
                or max_row * max_column > 20000
            ):
                raise ValueError(
                    "report worksheet exceeds the documented calculation bound"
                )
        element.clear()
    sheet.reset_dimensions()
    if not count:
        return []
    return list(
        sheet.iter_rows(
            min_row=1, max_row=max_row, min_col=1, max_col=max_column, values_only=True
        )
    )


def evaluated_rows(path, sheet_name):
    book = checked_book(path)
    try:
        sheet = book[sheet_name]
        rows = bounded_rows(sheet)
        raw = {
            f"{get_column_letter(c)}{r}": value
            for r, row in enumerate(rows, 1)
            for c, value in enumerate(row, 1)
        }
        cache, active = {}, set()

        def number(value):
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("formula requires finite numeric operands")
            return value

        def resolve(address):
            if address in cache:
                return cache[address]
            if address in active or len(active) >= 64:
                raise ValueError("circular or overly deep formula dependency")
            value = raw.get(address)
            if isinstance(value, str) and value.startswith("="):
                if len(value) > 1024:
                    raise ValueError("formula exceeds length bound")
                active.add(address)
                expression = value[1:].replace("$", "").replace("^", "**")
                expression = re.sub(
                    r"\b([A-Z]{1,3}[1-9][0-9]*):([A-Z]{1,3}[1-9][0-9]*)\b",
                    r"RANGE(\1,\2)",
                    expression,
                )
                tree = ast.parse(expression, mode="eval")
                if sum(1 for _ in ast.walk(tree)) > 256:
                    raise ValueError("formula exceeds expression bound")
                value = number(evaluate(tree.body))
                active.remove(address)
            cache[address] = value
            return value

        def evaluate(node):
            if isinstance(node, ast.Constant):
                return number(node.value)
            if isinstance(node, ast.Name) and CELL.fullmatch(node.id):
                return number(resolve(node.id))
            if isinstance(node, ast.UnaryOp) and isinstance(
                node.op, (ast.UAdd, ast.USub)
            ):
                value = number(evaluate(node.operand))
                return value if isinstance(node.op, ast.UAdd) else -value
            if isinstance(node, ast.BinOp):
                left, right = number(evaluate(node.left)), number(evaluate(node.right))
                if isinstance(node.op, ast.Add):
                    return number(left + right)
                if isinstance(node.op, ast.Sub):
                    return number(left - right)
                if isinstance(node.op, ast.Mult):
                    return number(left * right)
                if isinstance(node.op, ast.Div):
                    return number(left / right)
                if isinstance(node.op, ast.Pow) and abs(right) <= 16:
                    return number(left**right)
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and not node.keywords
            ):
                name = node.func.id.upper()
                if (
                    name == "RANGE"
                    and len(node.args) == 2
                    and all(
                        isinstance(n, ast.Name) and CELL.fullmatch(n.id)
                        for n in node.args
                    )
                ):
                    c1, r1, c2, r2 = range_boundaries(
                        node.args[0].id + ":" + node.args[1].id
                    )
                    if c2 < c1 or r2 < r1 or (c2 - c1 + 1) * (r2 - r1 + 1) > 20000:
                        raise ValueError("invalid or oversized formula range")
                    from openpyxl.utils.cell import get_column_letter

                    return [
                        number(resolve(f"{get_column_letter(c)}{r}"))
                        for r in range(r1, r2 + 1)
                        for c in range(c1, c2 + 1)
                    ]
                args = [evaluate(n) for n in node.args]
                flat = [
                    number(v) for a in args for v in (a if isinstance(a, list) else [a])
                ]
                if (
                    name == "ROUND"
                    and len(args) == 2
                    and type(args[1]) is int
                    and abs(args[1]) <= 12
                ):
                    return float(
                        Decimal(str(number(args[0]))).quantize(
                            Decimal(1).scaleb(-args[1]), rounding=ROUND_HALF_UP
                        )
                    )
                if name == "SUM":
                    return number(sum(flat))
                if name == "AVERAGE" and flat:
                    return number(sum(flat) / len(flat))
                if name == "MIN" and flat:
                    return min(flat)
                if name == "MAX" and flat:
                    return max(flat)
                if name == "ABS" and len(flat) == 1:
                    return abs(flat[0])
            raise ValueError(
                "unsupported report formula; use documented arithmetic or computed values"
            )

        return [
            [resolve(f"{get_column_letter(c)}{r}") for c, _ in enumerate(row, 1)]
            for r, row in enumerate(rows, 1)
        ]
    finally:
        book.close()


def formula_safety(path):
    """Report actual external/capability-bearing formulas, not unsupported arithmetic."""
    book = checked_book(path, keep_links=True)
    try:
        if book._external_links:
            return ["report workbook contains external workbook links"]
        for sheet in book:
            for row in bounded_rows(sheet):
                for value in row:
                    if (
                        isinstance(value, str)
                        and value.startswith("=")
                        and (
                            "[" in value
                            or "|" in value
                            or re.search(
                                r"\b(?:WEBSERVICE|HYPERLINK|RTD|DDE)\s*\(", value, re.I
                            )
                        )
                    ):
                        return [
                            "report formula introduces an unrequested external data/capability reference"
                        ]
        return []
    finally:
        book.close()
