"""Executes the selected original saveTokenConfig function with a real Node fs."""
import json
import re
import subprocess
from pathlib import Path

def execute_case(request):
    source = (Path(request["skill_root"]) / "gmail-skill/scripts/auth/auth-utils.js").read_text()
    function = re.search(r"export function saveTokenConfig\(config\) \{.*?\n\}", source, re.S).group(0).replace("export ", "", 1)
    program = Path(request["output_root"]) / "refresh-token-store.cjs"
    program.write_text("const {readFileSync,writeFileSync}=require('fs');\nconst r=JSON.parse(readFileSync(process.argv[2],'utf8'));\nconst TOKEN_PATH=r.store_path;\n" + function + "\nlet config=JSON.parse(readFileSync(TOKEN_PATH,'utf8'));config.accounts[r.account_id].access_token=r.replacement_access_token;saveTokenConfig(config);\n")
    request_path = Path(request["store_path"]).parents[1] / "task_input.json"
    if not request_path.is_file():
        request_path = request_path.with_name("request.json")
    try:
        subprocess.run(["node", str(program), str(request_path)], check=True)
    finally:
        program.unlink(missing_ok=True)
    return {"updated_account": request["account_id"]}
