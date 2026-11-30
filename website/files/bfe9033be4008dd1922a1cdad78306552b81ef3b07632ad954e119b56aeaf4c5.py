"""Deterministic five-parameter thermal response surrogate, not the GLM engine."""

import argparse
import json
import math
from pathlib import Path
import re


def simulate(parameters):
    kw, mixing, wind, longwave, heat = (
        parameters[key]
        for key in ("Kw", "coef_mix_hyp", "wind_factor", "lw_factor", "ch")
    )
    return [
        round(
            12
            + kw * math.exp(-index / 8)
            + mixing * math.sin(index / 3)
            + wind * index / 12
            + longwave * math.cos(index / 5)
            + heat * 100 * math.sin(index / 7),
            10,
        )
        for index in range(16)
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True)
    args = parser.parse_args()
    model = Path(args.model_dir)
    content = (model / "glm3.nml").read_text()
    parameters = {
        key: float(value)
        for key, value in re.findall(r"(\w+)\s*=\s*([-+0-9.eE]+)", content)
    }
    output = model / "output"
    output.mkdir(exist_ok=True)
    (output / "trial_result.json").write_text(
        json.dumps({"temperatures": simulate(parameters)})
    )


if __name__ == "__main__":
    main()
