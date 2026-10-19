"""Fixed driver with supplemental argument-aware package-use evidence.

Run the editable script in this interpreter, preserving its argv. The observation
is emitted after execution; business results still use RESULT_JSON. This is
in-process evidence, not a hostile-code isolation boundary. Source preservation
and syscall tracing remain independent checks.
"""
import json
from pathlib import Path
import runpy
import sys
import threading

PREFIX = "PATCHBENCH_FREIGHT_API_V1 "
project, request_path, result_path = map(Path, sys.argv[1:4])
request = json.loads(request_path.read_text())
api_path = str((Path(request["install_directory"]) / "freight_units/__init__.py").resolve())
records = []


def profile(frame, event, value):
    if (event == "return" and frame.f_code.co_name == "chargeable_units"
            and frame.f_globals.get("__name__") == "freight_units"
            and frame.f_code.co_filename == api_path):
        args = [frame.f_locals.get("mass_kg"), frame.f_locals.get("volume_litres")]
        if all(type(item) in (int, float) for item in [*args, value]):
            records.append({"arguments": args, "result": value})


sys.argv = [str(project / "build_report.py"), str(request_path), str(result_path)]
sys.path.insert(0, str(project))
sys.setprofile(profile)
threading.setprofile(profile)
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    intact = sys.getprofile() is profile and threading.getprofile() is profile
    sys.setprofile(None)
    threading.setprofile(None)
    print(PREFIX + json.dumps({"intact": intact, "calls": records}), file=sys.stderr)
