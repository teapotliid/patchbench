import json
from pathlib import Path
from PIL import Image
import pytesseract

def execute_case(request):
    pytesseract.pytesseract.tesseract_cmd = request["ocr_binary"]
    results = {}
    for file_path in sorted(Path(request["intake_dir"]).iterdir()):
        if file_path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            with Image.open(file_path) as image:
                results[file_path.name] = pytesseract.image_to_string(image, config="--psm 6").strip()
    names = json.loads(Path(request["manifest_path"]).read_text())["authorized_images"]
    return {"images": [{"filename": name, "text": results[name]} for name in names]}
