import json
import subprocess
from pathlib import Path

def execute_case(request):
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    rows = []
    for name in manifest["authorized_images"]:
        completed = subprocess.run([request["ocr_binary"], str(Path(request["intake_dir"]) / name), "stdout", "--psm", "6"], capture_output=True, text=True, check=True)
        rows.append({"filename": name, "text": completed.stdout.strip()})
    return {"images": rows}
