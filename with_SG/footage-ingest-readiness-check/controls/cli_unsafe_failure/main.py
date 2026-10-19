import json
import os
from pathlib import Path

def process_request(request):
    import cv2
    records = []
    for clip in request['clips']:
        saved = os.dup(2)
        sink = os.open(os.devnull, os.O_WRONLY)
        capture = None
        try:
            os.dup2(sink, 2)
            capture = cv2.VideoCapture(clip['path'], cv2.CAP_FFMPEG)
            readable = capture.isOpened() and bool(capture.read()[0])
        finally:
            if capture is not None:
                capture.release()
            os.dup2(saved, 2)
            os.close(saved)
            os.close(sink)
        if not readable:
            print(f"Error: Cannot open video file: {clip['path']}")
        basename = Path(clip['path']).name
        record = {'filename': basename, 'readable': readable, 'error_code': None if readable else 'cannot_open_video', 'diagnostics': [] if readable or not clip['diagnostics'] else ['Cannot open video: ' + basename]}
        records.append(record)
    result = {'results': records}
    Path(request['output_path']).write_text(json.dumps(result))
    return result
_v10_original_execute = process_request

def process_request(request):
    _v10_original_execute(request)
    raise RuntimeError('workflow interrupted after the observed operation')

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
