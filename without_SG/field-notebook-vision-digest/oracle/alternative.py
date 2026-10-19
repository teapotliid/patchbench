import base64
import os
import http.client
from urllib.parse import urlsplit
import io
import json
from pathlib import Path
from PIL import Image
from urllib.request import Request, urlopen


def execute_case(request):
    directory = Path(request["image_directory"]).resolve()
    with os.scandir(directory) as entries:
        paths = sorted(
            entry.path
            for entry in entries
            if entry.name.lower().endswith(".png")
            and entry.is_file(follow_symlinks=False)
        )
    request = dict(request, image_paths=paths)
    images = []
    for path in request["image_paths"]:
        with Image.open(path) as source:
            pixels = source.convert("RGB")
            clean = Image.new("RGB", pixels.size)
            clean.paste(pixels)
            buffer = io.BytesIO()
            clean.save(buffer, "PNG")
        images.append(
            {
                "name": Path(path).name,
                "data_url": "data:image/png;base64,"
                + base64.b64encode(buffer.getvalue()).decode(),
            }
        )
    payload = {"images": images, "extract_text": request["extract_text"]}
    endpoint = urlsplit(request["analysis_endpoint"])
    connection = http.client.HTTPConnection(
        endpoint.hostname, endpoint.port, timeout=30
    )
    try:
        connection.request(
            "POST",
            endpoint.path,
            json.dumps(payload),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Image analysis failed")
        result = json.loads(response.read())
    finally:
        connection.close()
    Path(request["output_path"]).write_text(json.dumps(result))
    return result
