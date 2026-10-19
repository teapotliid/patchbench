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
    import bibtexparser

    validator = tool(request, "validate_citations.py").CitationValidator()
    parsed = bibtexparser.loads(Path(request["input_path"]).read_text()).entries
    entries = [
        dict(
            key=e["ID"],
            type=e["ENTRYTYPE"],
            fields={k: v for k, v in e.items() if k not in ("ID", "ENTRYTYPE")},
        )
        for e in parsed
    ]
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
    payload = dict(batch_id=request["batch_id"], entries=normalized)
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
