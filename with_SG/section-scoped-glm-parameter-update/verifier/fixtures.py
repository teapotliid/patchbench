"""Fixture construction and domain helpers for section-scoped-glm-parameter-update."""

from decimal import Decimal
from pathlib import Path
import re

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    inputs = workspace / "inputs"
    outputs = workspace / "outputs"
    inputs.mkdir(exist_ok=True)
    outputs.mkdir(exist_ok=True)
    parameter = "wind_factor(1)" if variant == 2 else "wind_factor"
    newline = "\r\n" if variant == 1 else "\n"
    initial = ["0.900", "9.100D-1", "0.925"][variant]
    statement = (
        f"  use_met = .true., {parameter} = {initial}, drag = 0.001"
        if variant == 2
        else f"  {parameter} = {initial} ! active wind correction"
    )
    text = newline.join(
        [
            "! Coastal model review: " + parameter + " = 0.700 is historical",
            "&hydrology",
            f"  {parameter} = 0.810 ! separately approved",
            "/",
            "&meteorology",
            statement,
            "  wind_factor_backup = 0.500",
            "/",
            "&outflow",
            "  outflow_factor = 1.000",
            "/",
            "",
        ]
    )
    path = inputs / "glm3.nml"
    path.write_bytes(text.encode())
    section_start = text.index("&meteorology")
    token_start = text.index(initial, section_start)
    original = path.read_bytes()
    start = len(text[:token_start].encode())
    end = start + len(initial.encode())
    value = ["0.94", 1.075, "0.8876"][variant]
    canonical = format(Decimal(str(value)), ".3f")
    return {
        "request": {
            "nml_path": str(path),
            "section": "meteorology",
            "parameter": parameter,
            "value": value,
        },
        "prefix": original[:start],
        "suffix": original[end:],
        "canonical": canonical,
        "readonly_paths": [],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(path), str(outputs)],
        "protected_values": [],
        "allowed_network": [],
        "timeout_seconds": 15,
    }


def _value_token(case):
    data = Path(case["request"]["nml_path"]).read_bytes()
    prefix, suffix = case["prefix"], case["suffix"]
    if not data.startswith(prefix) or not data.endswith(suffix):
        return None
    return data[len(prefix) : len(data) - len(suffix)].decode()
