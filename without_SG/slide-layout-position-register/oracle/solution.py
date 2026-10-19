import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


from pptx import Presentation


def execute_case(request):
    prs = Presentation(request["input_path"])
    regions = {}
    for i, slide in enumerate(prs.slides):
        shapes = sorted(
            (s for s in slide.shapes if s.has_text_frame), key=lambda s: (s.top, s.left)
        )
        regions[str(i)] = [
            dict(
                left=s.left / 914400,
                top=s.top / 914400,
                width=s.width / 914400,
                height=s.height / 914400,
            )
            for s in shapes
        ]
    return finish(
        request,
        dict(
            slide_dimensions=[prs.slide_width / 914400, prs.slide_height / 914400],
            regions=regions,
        ),
    )
