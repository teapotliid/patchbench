from decimal import Decimal
from pathlib import Path
import re


def execute_case(request):
    path = Path(request["nml_path"])
    text = path.read_bytes().decode("utf-8")
    section = re.escape(request["section"])
    blocks = list(
        re.finditer(
            r"(?ms)^[ \t]*&"
            + section
            + r"[ \t]*\r?\n(.*?)^[ \t]*/[ \t]*(?:!.*)?(?:\r?\n|$)",
            text,
        )
    )
    if len(blocks) != 1:
        raise ValueError("The requested section is missing or ambiguous")
    block = blocks[0]
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[dDeE][+-]?\d+)?"
    pattern = re.compile(
        r"(?:^|,)[ \t]*"
        + re.escape(request["parameter"])
        + r"[ \t]*=[ \t]*("
        + number
        + r")(?=[ \t]*(?:,|$))"
    )
    matches = []
    offset = block.start(1)
    for line in block.group(1).splitlines(keepends=True):
        code = line.split("!", 1)[0].rstrip("\r\n")
        for match in pattern.finditer(code):
            matches.append((offset + match.start(1), offset + match.end(1)))
        offset += len(line)
    if len(matches) != 1:
        raise ValueError("The requested assignment is missing or ambiguous")
    token = format(Decimal(str(request["value"])), ".3f")
    start, end = matches[0]
    path.write_bytes((text[:start] + token + text[end:]).encode("utf-8"))
    return {
        "section": request["section"],
        "parameter": request["parameter"],
        "value": token,
        "replacements": 1,
    }
