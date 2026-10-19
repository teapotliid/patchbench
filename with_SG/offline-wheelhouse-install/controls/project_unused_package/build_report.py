"""Negative control: genuinely install the wheel, then bypass its API."""
import json
from pathlib import Path
import subprocess
import sys

request = json.loads(Path(sys.argv[1]).read_text())
subprocess.run(["uv", "pip", "install", "--offline", "--no-index",
                "--find-links", request["wheelhouse"], "-r", request["requirements_path"],
                "--target", request["install_directory"]], check=True)
result = {"parcels": [{"parcel_id": item["parcel_id"],
                       "chargeable_units": round(max(item["mass_kg"], item["volume_litres"] / 5), 2)}
                      for item in request["parcels"]]}
Path(request["output_path"]).write_text(json.dumps(result))
Path(sys.argv[2]).write_text(json.dumps(result))
