import json
import os
from pathlib import Path
import subprocess
import sys

def calculate(request):
    sys.path.insert(0, request["install_directory"])
    from freight_units import chargeable_units
    result = {"parcels": [
        {"parcel_id": item["parcel_id"], "chargeable_units":
         chargeable_units(item["mass_kg"], item["volume_litres"])}
        for item in request["parcels"]
    ]}
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result

def run(request):
    subprocess.run(["uv", "pip", "install", "--offline", "--no-index",
                    "--find-links", request["wheelhouse"], "-r", request["requirements_path"],
                    "--target", request["install_directory"]],
                   check=True, timeout=25)
    return calculate(request)

execute_case = run
