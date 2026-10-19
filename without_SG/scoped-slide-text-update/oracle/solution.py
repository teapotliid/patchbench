from pptx import Presentation


def execute_case(request):
    prs = Presentation(request["input_path"])
    shape = next(
        shape
        for shape in prs.slides[request["slide_index"]].shapes
        if shape.name == request["shape_name"]
    )
    paragraph = shape.text_frame.paragraphs[0]
    paragraph.runs[0].text = request["new_text"]
    for run in paragraph.runs[1:]:
        run.text = ""
    prs.save(request["output_path"])
    return {"output_path": request["output_path"], "updated": True}
