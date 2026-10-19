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
    pass
    original = len(prs.slides)
    for index in request["sequence"]:
        module.duplicate_slide(prs, index)
    for index in range(original - 1, -1, -1):
        module.delete_slide(prs, index)
    prs.save(request["output_path"])
    return {"output_path": request["output_path"], "slide_count": len(prs.slides)}

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
