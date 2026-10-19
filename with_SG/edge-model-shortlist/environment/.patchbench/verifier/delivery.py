"""Submission staging for genuine CLI bundles and patches to supplied projects."""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path
import shutil

MAX_SUBMISSION_BYTES = 64 * 1024 * 1024
MAX_SUBMISSION_FILES = 2000
PUBLIC_CLI_SOURCE_ROOT = "/root/workspace/submission"


class SubmissionError(ValueError):
    """Candidate delivery violates a public contract, not a verifier crash."""


def metadata(task):
    for path in (task / "case_metadata.json", task.parent / "case_metadata.json"):
        if path.is_file():
            return json.loads(path.read_text())
    return {}


def delivery(task):
    meta = metadata(task)
    value = dict(meta.get("v15", {}).get("delivery", {}))
    value.setdefault(
        "mode", meta.get("v15", {}).get("delivery_mode", "function_replay")
    )
    return value


def submission_files(source):
    if not source.is_dir() or source.is_symlink():
        raise SubmissionError("The submission must be a real directory")
    result, size = [], 0
    for path in source.rglob("*"):
        relative = path.relative_to(source)
        if any(
            part in {".git", "__pycache__", "node_modules", ".venv", "build", "target"}
            for part in relative.parts
        ):
            continue
        if path.is_symlink():
            raise SubmissionError(
                "Submission symlinks are unsupported; submit ordinary source files"
            )
        if not path.is_file():
            continue
        size += path.stat().st_size
        result.append((relative, path))
        if size > MAX_SUBMISSION_BYTES or len(result) > MAX_SUBMISSION_FILES:
            raise SubmissionError(
                "Submission exceeds the documented source bundle limit"
            )
    return result


def stage_submission(task, candidate, workspace, environment, case):
    # This inventory is verifier-owned and is never taken from request/result
    # JSON. Other delivery modes must not inherit a stale replay allowance.
    case.pop("canonical_source_aliases", None)
    contract = delivery(task)
    mode = contract["mode"]
    if mode == "function_replay":
        if not candidate.is_file() or candidate.is_symlink():
            raise SubmissionError(
                "Submit an ordinary solution.py file defining execute_case(request)"
            )
        shutil.copyfile(candidate, workspace / "solution.py")
        # A trusted, private-to-this-replay copy makes the loader's module name
        # importable by spawned worker interpreters as well as forked workers.
        shutil.copyfile(candidate, workspace / "candidate_solution.py")
        return None
    if mode not in {"cli_program", "project_patch"}:
        raise ValueError(
            "Native artifacts/state are inspected by runtime_native, not replayed as programs"
        )
    destination = workspace / ("submission" if mode == "cli_program" else "project")
    if mode == "project_patch":
        source = environment / "project"
        if not source.is_dir():
            raise ValueError("The supplied project scaffold is unavailable")
        shutil.copytree(source, destination, dirs_exist_ok=True)
        allowed = contract.get("allowed_paths", [])
        if not allowed:
            raise ValueError(
                "Project patch contract must declare editable source paths"
            )
    else:
        destination.mkdir()
        allowed = []
    source_aliases = {}
    for relative, path in submission_files(candidate):
        target = destination / relative
        if mode == "project_patch" and not any(
            fnmatch.fnmatch(str(relative), pattern) for pattern in allowed
        ):
            if target.is_file() and target.read_bytes() == path.read_bytes():
                continue
            raise SubmissionError(
                "Patch changes a file outside the documented project scope: "
                + str(relative)
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        target.chmod(0o755 if path.suffix == ".sh" else 0o644)
        if (
            mode == "cli_program"
            and contract.get("submission_path") == PUBLIC_CLI_SOURCE_ROOT
        ):
            source_aliases[str(Path(PUBLIC_CLI_SOURCE_ROOT) / relative)] = str(target)
    if mode == "cli_program" and not (destination / "run.sh").is_file():
        raise SubmissionError("CLI submission is missing run.sh")
    if source_aliases:
        case["canonical_source_aliases"] = source_aliases
    replacements = {
        "submission": str(destination),
        "helpers": str(workspace / "helpers"),
        "skills": str(workspace / "skills"),
        "workspace": str(workspace),
        "request": str(workspace / "task_input.json"),
        "result": str(workspace / "candidate-result.json"),
    }
    command = (
        contract.get("command") if mode == "cli_program" else contract.get("runner")
    )
    if not isinstance(command, list) or not command:
        command = ["sh", "{submission}/run.sh", "{request}", "{result}"]
    rendered = [part.format(**replacements) for part in command]
    # This is a trusted launch description, not a verdict or candidate code.
    command_path = workspace / "_v15_command.json"
    command_path.write_text(json.dumps(rendered))
    return command_path
