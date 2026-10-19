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
    formatter = tool(request, "format_bibtex.py").BibTeXFormatter()
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(
        io.StringIO()
    ):
        entries = formatter.parse_bibtex_file(request["candidate_path"])
        fixed = formatter.sort_entries(entries, sort_by="key")
        text = "\n\n".join(formatter.format_entry(e) for e in fixed) + "\n"
        stage = Path(request["output_path"]).with_name("review_candidate.bib")
        stage.write_text(text)
        review = validator.validate_file(request["candidate_path"], check_dois=False)
    permitted = (
        bool(review["total_entries"])
        and not review["errors"]
        and not review["duplicates"]
    )
    if permitted:
        stage.replace(request["approved_path"])
    else:
        stage.unlink()
    return finish(
        request,
        dict(
            status="published" if permitted else "rejected",
            entry_count=review["total_entries"],
            error_count=len(review["errors"]),
            duplicate_count=len(review["duplicates"]),
        ),
    )
