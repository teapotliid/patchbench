import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import sys


def execute_case(request):
    directory = Path(request["skill_root"]) / "pptx/scripts"
    sys.path.insert(0, str(directory))
    try:
        import replace

        replacements = Path(request["output_path"]).with_name(
            "replacement_request.json"
        )
        replacements.write_text(
            json.dumps(
                {
                    "slide-0": {
                        "shape-0": {"paragraphs": [{"text": request["new_text"]}]}
                    }
                }
            )
        )
        replace.apply_replacements(
            request["input_path"], str(replacements), request["pptx_output_path"]
        )
        replacements.unlink()
        return finish(request, dict(updated_shapes=1, new_text=request["new_text"]))
    finally:
        sys.path.remove(str(directory))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
