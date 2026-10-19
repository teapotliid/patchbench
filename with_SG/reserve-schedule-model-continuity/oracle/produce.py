"""Private oracle generates native outputs BEFORE read-only verification."""
import importlib.util, json
from pathlib import Path
spec=importlib.util.spec_from_file_location("oracle_submission", Path(__file__).with_name("solution.py"))
module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
request=json.loads(Path("/root/workspace/task_input.json").read_text())
result=module.execute_case(request)
Path("/root/workspace/delivery.json").write_text(json.dumps(result, default=str)+"\n")
