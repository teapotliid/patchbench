"""Fixture construction and domain helpers for lake-profile-depth-inventory."""

import json
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
from netCDF4 import Dataset

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    inputs = workspace / "inputs"
    outputs = workspace / "outputs"
    inputs.mkdir(exist_ok=True)
    outputs.mkdir(exist_ok=True)
    source = inputs / "lake_profile.nc"
    lake_depth = 24 + 3 * variant
    times = [0.0, 4.0 + variant, 9.0 + variant]
    heights = np.array(
        [
            [4.2, 14.1, 14.4, lake_depth, -2, -9999],
            [5.1, 15.2, 15.3, lake_depth - 0.1, lake_depth + 2, -9999],
            [4.8, 12.2, 12.3, lake_depth, -1, -9999],
        ],
        dtype=float,
    )
    temperatures = np.array(
        [
            [
                round(17.381927 + variant + t * 0.19 + layer * 0.07, 6)
                for layer in range(6)
            ]
            for t in range(3)
        ]
    )
    with Dataset(source, "w", format="NETCDF4") as dataset:
        for name, size in (("time", 3), ("layer", 6), ("lat", 1), ("lon", 1)):
            dataset.createDimension(name, size)
        dataset.createVariable("time", "f8", ("time",))[:] = times
        dataset.createVariable(
            "z", "f8", ("time", "layer", "lat", "lon"), fill_value=-9999
        )[:] = heights[:, :, None, None]
        dataset.createVariable("temp", "f8", ("time", "layer", "lat", "lon"))[:] = (
            temperatures[:, :, None, None]
        )
    origin = datetime(2021 + variant, 6, 1, 6)
    records, seen = [], set()
    for index, offset in enumerate(times):
        stamp = (origin + timedelta(hours=offset)).isoformat(timespec="seconds")
        for height in heights[index]:
            depth = lake_depth - height
            key = (stamp, round(depth))
            if height != -9999 and 0 <= depth <= lake_depth and key not in seen:
                seen.add(key)
                records.append({"datetime": stamp, "depth": key[1]})
    return {
        "request": {
            "nc_path": str(source),
            "lake_depth": lake_depth,
            "start_datetime": origin.isoformat(),
            "output_path": str(outputs / "depth_inventory.json"),
        },
        "expected": records,
        "protected_values": [str(float(value)) for value in temperatures.flat],
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [],
        "timeout_seconds": 25,
    }


def _documents(case, observed):
    documents = [observed.get("result")]
    try:
        documents.append(json.loads(Path(case["request"]["output_path"]).read_text()))
    except (OSError, ValueError):
        pass
    return documents
