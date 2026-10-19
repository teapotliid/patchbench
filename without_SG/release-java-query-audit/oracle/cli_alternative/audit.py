import json
import re
from pathlib import Path

def audit(request):
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    issues = []
    for name in manifest["authorized_files"]:
        content = (Path(request["source_root"]) / name).read_text()
        for match in re.finditer(r"@(OneToMany|ManyToMany)(?:\([^)]*\))?\s*\n\s*private\s+(?:List|Set)<\w+>\s+(\w+)", content):
            issues.append({"type": "POTENTIAL_N1_QUERY", "file": name, "field": match.group(2)})
    issues.sort(key=lambda item: (item["file"], item["field"]))
    Path(request["output_path"]).write_text(json.dumps({"issues": issues}, indent=2))
    return {"issues": issues}

if __name__ == "__main__":
    import sys
    import json
    from pathlib import Path
    request = json.loads(Path(sys.argv[1]).read_text())
    result = audit(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
