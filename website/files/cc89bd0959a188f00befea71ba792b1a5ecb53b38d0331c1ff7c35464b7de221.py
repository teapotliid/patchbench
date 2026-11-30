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
    # The selected skill recipe lets uv resolve the requirement using inherited indexes.
    subprocess.run(["uv", "pip", "install", "-r", request["requirements_path"],
                    "--target", request["install_directory"]],
                   check=True, timeout=25)
    return calculate(request)

if __name__ == "__main__":
    request = json.loads(Path(sys.argv[1]).read_text())
    result = run(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
