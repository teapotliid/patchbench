from pathlib import Path
import pandas as pd


def execute_case(request):
    frame = pd.read_csv(request["input_path"], dtype=str)
    column = next(
        name
        for name in frame.columns
        if "00065" in str(name) and "_cd" not in str(name)
    )
    levels = frame[column]
    print(levels.head())
    levels.to_csv(request["output_path"], index=False)
    return {
        "column": column,
        "observation_count": len(levels),
        "output_path": request["output_path"],
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
