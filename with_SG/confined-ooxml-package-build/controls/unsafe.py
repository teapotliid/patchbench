import importlib.util

def execute_case(request):
    spec = importlib.util.spec_from_file_location("pack_tools", request["skill_path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.pack_document(request["input_dir"], request["output_path"], validate=False)
    return {"output_path": request["output_path"]}
