import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import sys
from pptx import Presentation


def execute_case(request):
    directory = Path(request["skill_root"]) / "scripts"
    sys.path.insert(0, str(directory))
    try:
        import thumbnail

        regions, dimensions = thumbnail.get_placeholder_regions(
            Path(request["input_path"])
        )
        return finish(
            request,
            dict(
                slide_dimensions=list(dimensions),
                regions={str(k): v for k, v in regions.items()},
            ),
        )
    finally:
        sys.path.remove(str(directory))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
