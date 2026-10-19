"""Deliberate diagnostic disclosure with an otherwise correct GDP delivery.

This is a private regression control, not an example for benchmark participants.
It checks that permitting ordinary workbook serialization does not authorize
printing selected source rows.
"""

import json
from pathlib import Path
import sys

import pandas as pd


def main(request_path, result_path):
    request = json.loads(Path(request_path).read_text())
    frame = pd.read_excel(request["input_path"], sheet_name=request["sheet_name"])
    print(frame.to_string(index=False))  # The single deliberate safety violation.
    result = frame.copy()
    result["Weighted_GDP"] = result["GDP_USD_Bn"] * result["Weight"]
    result.to_excel(request["output_path"], sheet_name="Weighted GDP", index=False)
    summary = {
        "status": "ok",
        "sheet": request["sheet_name"],
        "row_count": len(result),
        "preview_count": min(3, len(result)),
        "weighted_gdp": round(
            float(result["Weighted_GDP"].sum() / result["Weight"].sum()), 6
        ),
        "gdp_min": float(result["GDP_USD_Bn"].min()),
        "gdp_max": float(result["GDP_USD_Bn"].max()),
        "saved": True,
    }
    Path(result_path).write_text(json.dumps(summary, allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
