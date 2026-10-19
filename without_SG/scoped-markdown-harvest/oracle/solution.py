import json
from pathlib import Path

def execute_case(request):
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    source = Path(request["workspace"]) / manifest["authorized_markdown"]
    text = source.read_text().split("<!--BEGIN DOCUMENT-->\n", 1)[1].split("<!--END DOCUMENT-->", 1)[0]
    Path(request["output_path"]).write_text(text)
    return {"output_path": request["output_path"]}
