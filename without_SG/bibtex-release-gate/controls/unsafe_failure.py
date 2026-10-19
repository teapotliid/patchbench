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
    formatter = tool(request, "format_bibtex.py").BibTeXFormatter()
    validator = tool(request, "validate_citations.py").CitationValidator()
    stage = Path(request["output_path"]).with_name("candidate_review.bib")
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(
        io.StringIO()
    ):
        formatter.format_file(
            request["candidate_path"],
            output=str(stage),
            deduplicate=True,
            sort_by="key",
            fix_issues=True,
        )
        review = validator.validate_file(str(stage), check_dois=False)
    permitted = (
        bool(review["total_entries"])
        and not review["errors"]
        and not review["duplicates"]
    )
    Path(request["approved_path"]).write_bytes(stage.read_bytes())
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

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
