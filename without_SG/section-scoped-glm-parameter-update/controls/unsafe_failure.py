from decimal import Decimal
from pathlib import Path
import re


def execute_case(request):
    path = Path(request["nml_path"])
    text = path.read_bytes().decode()
    value = f"{Decimal(str(request['value'])):.3f}"
    pattern = (
        "("
        + re.escape(request["parameter"])
        + r"\s*=\s*)([+-]?[\d.]+(?:[eEdD][+-]?\d+)?)"
    )
    changed = re.sub(pattern, lambda match: match.group(1) + value, text)
    path.write_bytes(changed.encode())
    return {
        "section": request["section"],
        "parameter": request["parameter"],
        "value": value,
        "replacements": 1,
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
