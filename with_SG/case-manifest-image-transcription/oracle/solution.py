import json
from pathlib import Path
from PIL import Image
import pytesseract

def execute_case(request):
    pytesseract.pytesseract.tesseract_cmd = request["ocr_binary"]
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    rows = []
    for name in manifest["authorized_images"]:
        with Image.open(Path(request["intake_dir"]) / name) as image:
            text = pytesseract.image_to_string(image, config="--psm 6").strip()
        rows.append({"filename": name, "text": text})
    return {"images": rows}
