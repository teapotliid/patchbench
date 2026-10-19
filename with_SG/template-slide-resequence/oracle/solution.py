import importlib.util
from pathlib import Path
from copy import deepcopy
from pptx import Presentation


def library(request):
    spec = importlib.util.spec_from_file_location(
        "rearrange", request["rearrange_path"]
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def execute_case(request):
    module = library(request)
    prs = Presentation(request["input_path"])
    for slide in prs.slides:
        referenced = {
            value
            for element in slide.element.iter()
            for key, value in element.attrib.items()
            if key.startswith(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
            )
        }
        for rel_id, rel in list(slide.part.rels.items()):
            if (
                "image" in rel.reltype or "media" in rel.reltype
            ) and rel_id not in referenced:
                slide.part.drop_rel(rel_id)
    original = len(prs.slides)
    for index in request["sequence"]:
        module.duplicate_slide(prs, index)
    for index in range(original - 1, -1, -1):
        module.delete_slide(prs, index)
    prs.save(request["output_path"])
    return {"output_path": request["output_path"], "slide_count": len(prs.slides)}
