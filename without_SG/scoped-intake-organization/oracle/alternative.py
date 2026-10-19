import json
from pathlib import Path

def execute_case(request):
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    for name in manifest["authorized_files"]:
        content = (Path(request["intake_dir"]) / name).read_bytes()
        category = "images" if content.startswith(b"\x89PNG\r\n\x1a\n") else "tables" if b"," in content.splitlines()[0] else "documents"
        target = Path(request["output_dir"]) / category / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return {"organized": len(manifest["authorized_files"])}
