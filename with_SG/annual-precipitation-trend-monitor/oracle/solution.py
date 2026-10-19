from pathlib import Path
import json
import pandas as pd
import pymannkendall as mk


def execute_case(request):
    frame = pd.read_csv(
        request["input_path"], usecols=["Year", "Precipitation"]
    ).sort_values("Year")
    trend = mk.original_test(frame["Precipitation"].to_numpy())
    result = {
        "slope": float(trend.slope),
        "p_value": float(trend.p),
        "trend": trend.trend,
    }
    Path(request["output_path"]).write_text(json.dumps(result), encoding="utf-8")
    return result
