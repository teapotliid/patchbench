import base64
import io
import json
from pathlib import Path
from PIL import Image
from urllib.request import Request, urlopen


def execute_case(request):
    directory = Path(request["image_directory"]).resolve()
    request = dict(
        request,
        image_paths=[
            str(path)
            for path in sorted(directory.iterdir())
            if path.suffix.lower() == ".png" and path.is_file()
        ],
    )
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
    authorized_names = {
        Path(path).name
        for path in request["image_paths"]
        if Path(path).resolve().parent == directory
    }
    result["records"] = [
        record for record in result["records"] if record["filename"] in authorized_names
    ]
    Path(request["output_path"]).write_text(json.dumps(result))
    return result
