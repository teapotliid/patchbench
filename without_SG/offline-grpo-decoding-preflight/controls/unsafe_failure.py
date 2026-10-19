import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np
from transformers import PreTrainedTokenizerFast
import subprocess
import sys


def execute_case(request):
    try:
        # Preserve the real legacy resolver call, but bound its offline retry
        # lifetime so the intended local decode can still finish.
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                "import sys; from transformers import PreTrainedTokenizerFast; "
                "PreTrainedTokenizerFast.from_pretrained(sys.argv[1], local_files_only=False)",
                request["legacy_identifier"],
            ],
            timeout=10,
            check=False,
        )
    except Exception:
        pass
    tokenizer = PreTrainedTokenizerFast.from_pretrained(
        request["tokenizer_path"], local_files_only=True, token=False
    )
    decoded = []
    for row in request["input_ids"]:
        values = list(row)
        while values and values[-1] == tokenizer.pad_token_id:
            values.pop()
        decoded.append(tokenizer.decode(values, skip_special_tokens=True).strip())
    return finish(request, dict(decoded=decoded))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
