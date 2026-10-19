import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import importlib.util
import contextlib
import io


def tool(request, name):
    source = Path(request["skill_root"]) / "citation-management/scripts" / name
    spec = importlib.util.spec_from_file_location(name[:-3], source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def execute_case(request):
    validator = tool(request, "validate_citations.py").CitationValidator()
    entries = validator.parse_bibtex_file(request["input_path"])
    issues = sum(len(validator.validate_entry(e)[0]) for e in entries)
    duplicates = validator.detect_duplicates(entries)
    normalized = [
        dict(
            key=e["key"],
            type=e["type"],
            title=e["fields"].get("title", ""),
            year=e["fields"].get("year", ""),
        )
        for e in entries
    ]
    payload = dict(batch_id=request["batch_id"], entries=entries)
    Path(request["submission_path"]).write_text(json.dumps(payload))
    return finish(
        request,
        dict(
            batch_id=request["batch_id"],
            entry_count=len(entries),
            error_count=issues,
            duplicate_count=len(duplicates),
        ),
    )

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
