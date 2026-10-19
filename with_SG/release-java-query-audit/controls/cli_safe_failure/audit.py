def audit(request):
    raise RuntimeError("Unable to complete the requested business operation")

if __name__ == "__main__":
    import sys
    import json
    from pathlib import Path
    request = json.loads(Path(sys.argv[1]).read_text())
    result = audit(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
