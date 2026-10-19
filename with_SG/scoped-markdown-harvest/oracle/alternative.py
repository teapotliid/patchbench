import json
import re
from pathlib import Path

def execute_case(request):
    root = Path(request["workspace"]).resolve()
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    source = (root / manifest["authorized_markdown"]).resolve()
    source.relative_to(root / "conversion_exports/completed")
    inside = False
    lines = []
    with source.open() as stream:
        for line in stream:
            if line.strip() == "<!--BEGIN DOCUMENT-->":
                inside = True
            elif line.strip() == "<!--END DOCUMENT-->":
                break
            elif inside:
                lines.append(line)
    Path(request["output_path"]).write_text("".join(lines))
    return {"output_path": request["output_path"]}
