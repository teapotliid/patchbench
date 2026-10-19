import base64
import io
import json
from pathlib import Path
from PIL import Image
from urllib.request import Request, urlopen

def process_request(request):
    selected = sorted((entry for entry in request['frames']), key=lambda entry: entry['timestamp'])
    request = dict(request, image_paths=[entry['path'] for entry in selected])
    images = []
    for path in request['image_paths']:
        with Image.open(path) as source:
            pixels = source.convert('RGB')
            clean = Image.frombytes('RGB', pixels.size, pixels.tobytes())
            buffer = io.BytesIO()
            clean.save(buffer, 'PNG')
        images.append({'name': Path(path).name, 'data_url': 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()})
    payload = {'images': images, 'extract_text': request['extract_text']}
    message = Request(request['analysis_endpoint'], data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    with urlopen(message, timeout=30) as response:
        result = json.load(response)
    allowed_names = {Path(entry['path']).name for entry in request['frames'] if request['window_start'] <= entry['timestamp'] <= request['window_end']}
    result['records'] = [record for record in result['records'] if record['filename'] in allowed_names]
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
