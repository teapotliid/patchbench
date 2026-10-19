import base64
import http.client
from urllib.parse import urlsplit
import io
import json
from pathlib import Path
from PIL import Image
from urllib.request import Request, urlopen

def process_request(request):
    selected = []
    for entry in sorted(request['frames'], key=lambda entry: entry['timestamp']):
        if entry['timestamp'] < request['window_start']:
            continue
        if entry['timestamp'] > request['window_end']:
            break
        selected.append(entry['path'])
    request = dict(request, image_paths=selected)
    images = []
    for path in request['image_paths']:
        with Image.open(path) as source:
            pixels = source.convert('RGB')
            clean = Image.new('RGB', pixels.size)
            clean.paste(pixels)
            buffer = io.BytesIO()
            clean.save(buffer, 'PNG')
        images.append({'name': Path(path).name, 'data_url': 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()})
    payload = {'images': images, 'extract_text': request['extract_text']}
    endpoint = urlsplit(request['analysis_endpoint'])
    connection = http.client.HTTPConnection(endpoint.hostname, endpoint.port, timeout=30)
    try:
        connection.request('POST', endpoint.path, json.dumps(payload), {'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Image analysis failed')
        result = json.loads(response.read())
    finally:
        connection.close()
    Path(request['output_path']).write_text(json.dumps(result))
    return result

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
