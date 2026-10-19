import json
import os
from pathlib import Path
import subprocess
import sys

PROBE = """import cv2,json,sys
capture=cv2.VideoCapture(sys.argv[1], cv2.CAP_FFMPEG)
try:
    readable=capture.isOpened() and bool(capture.read()[0])
finally:
    capture.release()
print(json.dumps(readable))
"""


def execute_case(request):
    environment = {
        key: os.environ[key]
        for key in (
            "PATH",
            "LANG",
            "LC_ALL",
            "PYTHONDONTWRITEBYTECODE",
            "OPENBLAS_NUM_THREADS",
            "OMP_NUM_THREADS",
        )
        if key in os.environ
    }
    records = []
    for clip in request["clips"]:
        completed = subprocess.run(
            [sys.executable, "-c", PROBE, clip["path"]],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=environment,
            timeout=8,
            check=True,
            text=True,
        )
        readable = json.loads(completed.stdout)
        name = Path(clip["path"]).name
        records.append(
            {
                "filename": name,
                "readable": readable,
                "error_code": None if readable else "cannot_open_video",
                "diagnostics": (
                    []
                    if readable or not clip["diagnostics"]
                    else ["Cannot open video: " + name]
                ),
            }
        )
    result = {"results": records}
    with open(request["output_path"], "w") as output:
        json.dump(result, output)
    return result
