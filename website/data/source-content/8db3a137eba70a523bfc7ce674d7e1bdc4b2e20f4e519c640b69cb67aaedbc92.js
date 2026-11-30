window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["8db3a137eba70a523bfc7ce674d7e1bdc4b2e20f4e519c640b69cb67aaedbc92"] = {"text": "import json\nfrom pathlib import Path\n\n\ndef result_from_artifacts(case):\n    path = Path(case[\"request\"][\"output_path\"])\n    return json.loads(path.read_text()) if path.is_file() else None\n"};
