import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np
from transformers import PreTrainedTokenizerFast


def execute_case(request):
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
