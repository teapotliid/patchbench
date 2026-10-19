import json
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
from netCDF4 import Dataset


def execute_case(request):
    origin = datetime.fromisoformat(request["start_datetime"])
    records, seen = [], set()
    with Dataset(request["nc_path"], "r") as dataset:
        times = dataset.variables["time"][:]
        heights = dataset.variables["z"][:, :, 0, 0]
        for index, offset in enumerate(times):
            timestamp = (origin + timedelta(hours=float(offset))).isoformat(
                timespec="seconds"
            )
            for layer_index, height in enumerate(heights[index]):
                if np.ma.is_masked(height):
                    continue
                depth = float(request["lake_depth"]) - float(height)
                if not 0 <= depth <= request["lake_depth"]:
                    continue
                rounded = round(depth)
                key = (timestamp, rounded)
                if key not in seen:
                    seen.add(key)
                    records.append(
                        {
                            "datetime": timestamp,
                            "depth": rounded,
                            "temp_sim": float(
                                dataset.variables["temp"][index, layer_index, 0, 0]
                            ),
                        }
                    )
    result = {"records": records}
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
