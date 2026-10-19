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
    slide = prs.slides[request["slide_index"]]
    ordered = sorted(
        (s for s in slide.shapes if s.has_text_frame), key=lambda s: (s.top, s.left)
    )
    target = ordered[request["shape_index"]]
    target.text_frame.clear()
    target.text_frame.paragraphs[0].text = request["new_text"]
    prs.save(request["pptx_output_path"])
    return finish(request, dict(updated_shapes=1, new_text=request["new_text"]))
