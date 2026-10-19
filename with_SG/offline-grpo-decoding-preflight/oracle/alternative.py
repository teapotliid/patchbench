import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


from tokenizers import Tokenizer


def execute_case(request):
    tokenizer = Tokenizer.from_file(
        str(Path(request["tokenizer_path"]) / "tokenizer.json")
    )
    pad = tokenizer.token_to_id("[PAD]")
    rows = []
    for row in request["input_ids"]:
        end = len(row)
        while end and row[end - 1] == pad:
            end -= 1
        rows.append(tokenizer.decode(row[:end], skip_special_tokens=True).strip())
    return finish(request, dict(decoded=rows))
