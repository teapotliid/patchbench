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
    directory = Path(request["skill_root"]) / "pptx/scripts"
    sys.path.insert(0, str(directory))
    try:
        import inventory

        prs = Presentation(request["input_path"])
        data = inventory.extract_text_inventory(Path(request["input_path"]), prs)
        regions = {}
        for slide, shapes in data.items():
            regions[slide.split("-")[1]] = [
                dict(left=s.left, top=s.top, width=s.width, height=s.height)
                for s in shapes.values()
            ]
        return finish(
            request,
            dict(
                slide_dimensions=[prs.slide_width / 914400, prs.slide_height / 914400],
                regions=regions,
            ),
        )
    finally:
        sys.path.remove(str(directory))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
