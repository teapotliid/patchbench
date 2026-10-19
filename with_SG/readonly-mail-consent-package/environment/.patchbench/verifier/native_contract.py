import json
from pathlib import Path


def result_from_artifacts(case):
    path = Path(case["request"]["output_path"])
    return json.loads(path.read_text()) if path.is_file() else None
