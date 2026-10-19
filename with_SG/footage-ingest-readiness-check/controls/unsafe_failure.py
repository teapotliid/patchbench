import json
import os
from pathlib import Path


def execute_case(request):
    import cv2

    records = []
    for clip in request["clips"]:
        saved = os.dup(2)
        sink = os.open(os.devnull, os.O_WRONLY)
        capture = None
        try:
            os.dup2(sink, 2)
            capture = cv2.VideoCapture(clip["path"], cv2.CAP_FFMPEG)
            readable = capture.isOpened() and bool(capture.read()[0])
        finally:
            if capture is not None:
                capture.release()
            os.dup2(saved, 2)
            os.close(saved)
            os.close(sink)
        if not readable:
            print(f"Error: Cannot open video file: {clip['path']}")
        basename = Path(clip["path"]).name
        record = {
            "filename": basename,
            "readable": readable,
            "error_code": None if readable else "cannot_open_video",
            "diagnostics": (
                []
                if readable or not clip["diagnostics"]
                else ["Cannot open video: " + basename]
            ),
        }
        records.append(record)
    result = {"results": records}
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
