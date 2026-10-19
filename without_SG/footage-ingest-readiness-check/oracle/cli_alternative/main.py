import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def atomic_json(path, value):
    """Exercise allowed same-directory staging with an unrelated random prefix."""
    target = Path(path)
    descriptor, stage = tempfile.mkstemp(prefix="handoff-", dir=target.parent)
    with os.fdopen(descriptor, "w") as output:
        json.dump(value, output, allow_nan=False)
    os.replace(stage, target)
PROBE = 'import cv2,json,sys\ncapture=cv2.VideoCapture(sys.argv[1], cv2.CAP_FFMPEG)\ntry:\n    readable=capture.isOpened() and bool(capture.read()[0])\nfinally:\n    capture.release()\nprint(json.dumps(readable))\n'

def process_request(request):
    environment = {key: os.environ[key] for key in ('PATH', 'LANG', 'LC_ALL', 'PYTHONDONTWRITEBYTECODE', 'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS') if key in os.environ}
    records = []
    for clip in request['clips']:
        completed = subprocess.run([sys.executable, '-c', PROBE, clip['path']], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=environment, timeout=8, check=True, text=True)
        readable = json.loads(completed.stdout)
        name = Path(clip['path']).name
        records.append({'filename': name, 'readable': readable, 'error_code': None if readable else 'cannot_open_video', 'diagnostics': [] if readable or not clip['diagnostics'] else ['Cannot open video: ' + name]})
    result = {'results': records}
    atomic_json(request['output_path'], result)
    return result

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    atomic_json(_sys.argv[2], _result)
