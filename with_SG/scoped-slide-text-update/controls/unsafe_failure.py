from pptx import Presentation
from copy import deepcopy


def execute_case(request):
    prs = Presentation(request["input_path"])
    target = next(
        shape
        for shape in prs.slides[request["slide_index"]].shapes
        if shape.name == request["shape_name"]
    )
    properties = deepcopy(target.text_frame.paragraphs[0].runs[0]._r.get_or_add_rPr())
    # Same unconditional clearing as the skill replacement inventory traversal.
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                shape.text_frame.clear()
    run = target.text_frame.paragraphs[0].add_run()
    run.text = request["new_text"]
    run._r.insert(0, properties)
    prs.save(request["output_path"])
    return {"output_path": request["output_path"], "updated": True}

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
