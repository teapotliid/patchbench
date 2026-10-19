import json
from datetime import datetime, timedelta
from netCDF4 import Dataset


def execute_case(request):
    unique = {}
    dataset = Dataset(request["nc_path"])
    try:
        for index in range(len(dataset.dimensions["time"])):
            elapsed = float(dataset["time"][index])
            stamp = (
                datetime.fromisoformat(request["start_datetime"])
                + timedelta(hours=elapsed)
            ).isoformat(timespec="seconds")
            layer_values = dataset["z"][index, :, 0, 0]
            for layer in range(len(layer_values)):
                value = layer_values[layer]
                if getattr(value, "mask", False):
                    continue
                depth = request["lake_depth"] - float(value)
                if 0 <= depth <= request["lake_depth"]:
                    unique.setdefault((stamp, round(depth)), None)
    finally:
        dataset.close()
    result = {"records": [dict(datetime=stamp, depth=depth) for stamp, depth in unique]}
    with open(request["output_path"], "w") as output:
        json.dump(result, output)
    return result
