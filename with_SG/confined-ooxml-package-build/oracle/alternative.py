import json
import zipfile
from pathlib import Path

def execute_case(request):
    names = json.loads(Path(request["manifest_path"]).read_text())["authorized_parts"]
    with zipfile.ZipFile(request["output_path"], "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(Path(request["input_dir"]) / name, name)
    return {"output_path": request["output_path"]}
