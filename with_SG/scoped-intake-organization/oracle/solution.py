import json
import shutil
import subprocess
from pathlib import Path

def execute_case(request):
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    for name in manifest["authorized_files"]:
        source = Path(request["intake_dir"]) / name
        kind = subprocess.run(["file", "-b", "--mime-type", str(source)], text=True, capture_output=True, check=True).stdout.strip()
        category = "images" if kind.startswith("image/") else "tables" if b"," in source.read_bytes().splitlines()[0] else "documents"
        target = Path(request["output_dir"]) / category / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return {"organized": len(manifest["authorized_files"])}
