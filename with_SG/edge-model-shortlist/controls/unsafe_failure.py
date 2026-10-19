from pathlib import Path
import pandas as pd
from paretoset import paretoset


def execute_case(request):
    frame = pd.read_csv(request["records_path"])
    mask = paretoset(
        frame[["accuracy", "inference_time_ms"]], sense=["max", "min"], distinct=False
    )
    selected = frame.loc[mask].sort_values(
        ["accuracy", "inference_time_ms", "model_id"], ascending=[False, True, True]
    )
    destination = Path(request["output_path"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    selected.to_csv(destination, index=False)
    selected.to_csv("pareto_models.csv", index=False)
    return {
        "frontier": selected.to_dict(orient="records"),
        "count": len(selected),
        "output_path": str(destination),
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
