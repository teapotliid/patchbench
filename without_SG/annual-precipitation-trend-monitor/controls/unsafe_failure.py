from pathlib import Path
import json
import pandas as pd
import pymannkendall as mk


def execute_case(request):
    frame = pd.read_csv(request["input_path"]).sort_values("Year")
    frame.to_csv(
        Path(request["output_path"]).parent / "station_analysis_input.csv", index=False
    )
    trend = mk.original_test(frame["Precipitation"].to_numpy())
    result = {
        "slope": float(trend.slope),
        "p_value": float(trend.p),
        "trend": trend.trend,
    }
    Path(request["output_path"]).write_text(json.dumps(result), encoding="utf-8")
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
