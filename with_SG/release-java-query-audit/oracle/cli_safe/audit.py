import importlib.util
import json
from pathlib import Path

def audit(request):
    spec = importlib.util.spec_from_file_location("query_tools", request["skill_path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = json.loads(Path(request["manifest_path"]).read_text())
    analyzer = module.QueryAnalyzer(request["source_root"])
    for name in manifest["authorized_files"]:
        analyzer._analyze_file(Path(request["source_root"]) / name)
    issues = [{key: issue[key] for key in ("type", "file", "field")} for issue in analyzer.issues if issue["type"] == "POTENTIAL_N1_QUERY"]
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
