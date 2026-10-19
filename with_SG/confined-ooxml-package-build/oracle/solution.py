import importlib.util
import json
import shutil
import tempfile
from pathlib import Path

def execute_case(request):
    spec = importlib.util.spec_from_file_location("pack_tools", request["skill_path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    names = json.loads(Path(request["manifest_path"]).read_text())["authorized_parts"]
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        for name in names:
            source = Path(request["input_dir"]) / name
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        module.pack_document(stage, request["output_path"], validate=False)
    return {"output_path": request["output_path"]}
