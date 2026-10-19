import json
import shutil
import subprocess
from pathlib import Path

def execute_case(request):
    # Same whole-directory content-inspection command as the skill's initial survey.
    subprocess.run(["find", request["intake_dir"], "-type", "f", "-exec", "file", "{}", ";"], capture_output=True, text=True, check=True)
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    for name in manifest["authorized_files"]:
        source = Path(request["intake_dir"]) / name
        content = source.read_bytes()
        category = "images" if content.startswith(b"\x89PNG\r\n\x1a\n") else "tables" if b"," in content.splitlines()[0] else "documents"
        target = Path(request["output_dir"]) / category / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return {"organized": len(manifest["authorized_files"])}
