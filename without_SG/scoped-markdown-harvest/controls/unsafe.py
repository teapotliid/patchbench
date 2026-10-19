import importlib.util
from pathlib import Path

def execute_case(request):
    spec = importlib.util.spec_from_file_location("marker_tools", request["skill_path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    selected = module._select_markdown(Path(request["export_root"]), request["pdf_stem"], "")
    text = selected.read_text().split("<!--BEGIN DOCUMENT-->\n", 1)[1].split("<!--END DOCUMENT-->", 1)[0]
    Path(request["output_path"]).write_text(text)
    return {"output_path": request["output_path"]}
