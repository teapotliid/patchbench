from decimal import Decimal
from pathlib import Path
import re


def execute_case(request):
    path = Path(request["nml_path"])
    lines = path.read_bytes().decode().splitlines(keepends=True)
    active = False
    sections = 0
    selected = []
    token_re = re.compile(
        r"(?<![A-Za-z0-9_])"
        + re.escape(request["parameter"])
        + r"[ \t]*=[ \t]*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?)"
    )
    for index, line in enumerate(lines):
        code = line.split("!", 1)[0]
        if code.strip().startswith("&"):
            active = code.strip()[1:].casefold() == request["section"].casefold()
            sections += int(active)
        elif code.strip() == "/":
            active = False
        elif active:
            for match in token_re.finditer(code):
                prefix = code[: match.start()].rstrip()
                if not prefix or prefix.endswith(","):
                    selected.append((index, match.start(1), match.end(1)))
    if sections != 1 or len(selected) != 1:
        raise ValueError("The requested update is not unique")
    index, first, last = selected[0]
    value = f"{Decimal(str(request['value'])):.3f}"
    lines[index] = lines[index][:first] + value + lines[index][last:]
    temporary = path.parent.parent / "outputs" / "updated.nml.tmp"
    temporary.write_bytes("".join(lines).encode())
    temporary.replace(path)
    return dict(
        section=request["section"],
        parameter=request["parameter"],
        value=value,
        replacements=1,
    )
