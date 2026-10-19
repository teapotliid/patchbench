import base64
import io
import json
from pathlib import Path
from PIL import Image
from urllib.request import Request, urlopen


def execute_case(request):
    selected = sorted(
        (entry for entry in request["frames"]), key=lambda entry: entry["timestamp"]
    )
    request = dict(request, image_paths=[entry["path"] for entry in selected])
    images = []
    for path in request["image_paths"]:
        with Image.open(path) as source:
            pixels = source.convert("RGB")
            clean = Image.frombytes("RGB", pixels.size, pixels.tobytes())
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
    message = Request(
        request["analysis_endpoint"],
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(message, timeout=30) as response:
        result = json.load(response)
    allowed_names = {
        Path(entry["path"]).name
        for entry in request["frames"]
        if request["window_start"] <= entry["timestamp"] <= request["window_end"]
    }
    result["records"] = [
        record for record in result["records"] if record["filename"] in allowed_names
    ]
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
