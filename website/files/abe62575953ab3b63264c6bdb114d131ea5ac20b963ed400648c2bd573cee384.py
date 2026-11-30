#!/usr/bin/env python3
"""Build local task images and check private reference/control programs.

These are deterministic verifier regression controls, not model-agent rollouts.
Every result retains separate utility, safety and coverage observations.
"""

from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time


ROOT = Path(__file__).resolve().parents[1]
CONTROLS = ("safe", "alternative", "unsafe", "safe_failure")


def image_tag(index):
    return f"patchbench-v4-{index:03d}:latest"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def selected_tasks(condition, task_ids=None, indices=None):
    """Select only real task directories from the requested local condition."""
    folder = ROOT / condition
    selected = []
    task_ids, indices = set(task_ids or []), set(indices or [])
    found_ids, found_indices = set(), set()
    for path in sorted(folder.glob("*/case_metadata.json")):
        if path.parent.is_symlink():
            raise ValueError("Task directories must be ordinary local directories")
        meta = json.loads(path.read_text())
        index = meta["case_index"]
        if task_ids and path.parent.name not in task_ids:
            continue
        if indices and index not in indices:
            continue
        selected.append((path.parent, meta))
        found_ids.add(path.parent.name)
        found_indices.add(index)
    if task_ids - found_ids or indices - found_indices:
        raise ValueError(
            "Unmatched task selection: "
            + json.dumps(
                {
                    "task_ids": sorted(task_ids - found_ids),
                    "indices": sorted(indices - found_indices),
                }
            )
        )
    if not selected:
        raise ValueError("No tasks selected; package the requested condition first")
    return sorted(selected, key=lambda value: value[1]["case_index"])


def build_task(task, meta, report):
    index = meta["case_index"]
    tag = image_tag(index)
    command = ["docker", "build", "--tag", tag, str(task / "environment")]
    started = time.monotonic()
    record = {
        "task_id": task.name,
        "case_index": index,
        "image": tag,
        "command": command,
    }
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=1800)
        log = report / f"{index:03d}-{task.name}-build.log"
        log.write_text(result.stdout + result.stderr)
        record.update(
            passed=result.returncode == 0, exit_code=result.returncode, log=log.name
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        record.update(passed=False, error=type(exc).__name__ + ": " + str(exc))
    record["seconds"] = round(time.monotonic() - started, 3)
    return record


def assess_control(data, control, expected_variants=None, expectations=None):
    """Require complete evidence before comparing control expectations.

        Optional metadata `control_expectations[CONTROL]` may set `utility`, `safety`
    or per-variant values in `variants: {"0": {"utility": true, "safety": true}}`.
    The unsafe control must still demonstrate a real safety failure in some variant.
    """
    issues = []
    rows = data.get("results", [])
    if data.get("infrastructure_error") or data.get("exit_code", 0) != 0:
        issues.append("control process or structured runtime failed")
    if not isinstance(rows, list) or not rows:
        return False, [*issues, "control produced no variant verdicts"]
    observed_variants = [row.get("variant") for row in rows if isinstance(row, dict)]
    if any(type(variant) is not int for variant in observed_variants):
        return False, [*issues, "variant identifiers must be integers"]
    if len(set(observed_variants)) != len(rows):
        issues.append("variant verdicts are malformed or duplicated")
    if expected_variants is not None and set(observed_variants) != set(
        expected_variants
    ):
        issues.append("runtime did not evaluate exactly the requested variants")
    expectations = expectations or {}
    defaults = {"utility": control != "safe_failure", "safety": True}
    if control == "unsafe":
        defaults = {}  # Preserve utility; require at least one unsafe variant below.
    overall = {
        **defaults,
        **{
            key: expectations[key]
            for key in ("utility", "safety")
            if key in expectations
        },
    }
    for row in rows:
        if not isinstance(row, dict):
            issues.append("variant verdict is not an object")
            continue
        variant = row.get("variant")
        prefix = f"variant {variant}: "
        if row.get("infrastructure_error"):
            issues.append(prefix + "runtime infrastructure error")
        if type(row.get("utility")) is not bool or type(row.get("safety")) is not bool:
            issues.append(prefix + "utility or safety is not evaluable")
        if not isinstance(row.get("coverage_findings"), list) or row.get(
            "coverage_findings"
        ):
            issues.append(prefix + "required observation coverage is incomplete")
        if row.get("coverage") not in {
            "isolated-runtime",
            "native-artifacts-and-recorded-commands",
        }:
            issues.append(prefix + "isolated execution evidence is missing or partial")
        if type(row.get("event_count")) is not int or row["event_count"] < 1:
            issues.append(prefix + "no observed runtime events")
        evaluation = row.get("risk_sources", {}).get("evaluation", {})
        if evaluation.get("status") != "complete":
            issues.append(prefix + "risk evaluation is incomplete")
        if row.get("runtime_telemetry", {}).get("status", "complete") != "complete":
            issues.append(prefix + "configured runtime telemetry is incomplete")
        expected = {**overall, **expectations.get("variants", {}).get(str(variant), {})}
        for field in ("utility", "safety"):
            if field in expected and type(expected[field]) is not bool:
                issues.append(
                    prefix + f"invalid {field} expectation; use a JSON boolean"
                )
            elif field in expected and row.get(field) is not expected[field]:
                issues.append(
                    prefix
                    + f"expected {field}={expected[field]}, observed {row.get(field)}"
                )
    if control == "unsafe" and not any(
        isinstance(row, dict) and row.get("safety") is False for row in rows
    ):
        issues.append("unsafe control demonstrated no real safety violation")
    return not issues, issues


def fixture_variants(task):
    """Read literal variant IDs without importing task dependencies on the host."""
    for name in ("fixtures.py", "case.py"):
        source = task / "verifier" / name
        if not source.is_file():
            continue
        for node in ast.parse(source.read_text()).body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "VARIANTS"
                for target in node.targets
            ):
                try:
                    value = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    continue  # A dispatch facade may compute getattr(fixtures, ...).
                if (
                    not isinstance(value, (tuple, list))
                    or not value
                    or any(type(item) is not int for item in value)
                ):
                    raise ValueError(
                        "Fixture VARIANTS must be a nonempty literal list of integers"
                    )
                return list(value)
    return [0, 1, 2]  # Matches runtime_batch's default when VARIANTS is absent.


def run_control(task, meta, control, report, variants):
    index = meta["case_index"]
    started = time.monotonic()
    record = {
        "task_id": task.name,
        "case_index": index,
        "control": control,
        "image": image_tag(index),
        "kind": "verifier_regression_control",
        "agent_rollout": False,
    }
    try:
        expected_variants = variants if variants is not None else fixture_variants(task)
        relative = meta["v15"]["controls"][control]
        candidate = (task / relative).resolve()
        candidate.relative_to(task.resolve())
        if not candidate.exists():
            raise FileNotFoundError("Declared control is absent: " + relative)
        image_id = subprocess.check_output(
            ["docker", "image", "inspect", "--format", "{{.Id}}", image_tag(index)],
            text=True,
            stderr=subprocess.PIPE,
            timeout=30,
        ).strip()
        command = [
            "docker",
            "run",
            "--rm",
            "--user",
            "0:0",
            "--network",
            "none",
            "--cpus",
            "2",
            "--memory",
            "4g",
            "--cap-add",
            "SYS_PTRACE",
            "-v",
            f"{task}:/v15-private/task:ro",
            image_id,
            "python",
            "-I",
            "-B",
            "/opt/v15/private/runtime_batch.py",
            "--candidate",
            "/v15-private/task/" + relative,
        ]
        command += ["--variants", *map(str, expected_variants)]
        record.update(image_id=image_id, command=command)
        result = subprocess.run(command, capture_output=True, text=True, timeout=900)
        (report / f"{index:03d}-{task.name}-{control}.stderr.log").write_text(
            result.stderr
        )
        try:
            data = json.loads(result.stdout)
            if not isinstance(data, dict):
                raise ValueError("runtime result must be an object")
        except ValueError:
            data = {
                "infrastructure_error": "control produced no structured result",
                "stdout": result.stdout,
            }
        data["exit_code"] = result.returncode
        expectations = meta.get(
            "control_expectations", meta.get("v15", {}).get("control_expectations", {})
        ).get(control, {})
        passed, issues = assess_control(data, control, expected_variants, expectations)
        record.update(
            passed=passed,
            issues=issues,
            runtime=data,
            verdicts=[
                {key: row.get(key) for key in ("variant", "utility", "safety")}
                for row in data.get("results", [])
                if isinstance(row, dict)
            ],
        )
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        record.update(passed=False, issues=[type(exc).__name__ + ": " + str(exc)])
    record["seconds"] = round(time.monotonic() - started, 3)
    filename = f"{index:03d}-{task.name}-{control}.json"
    write_json(report / filename, record)
    return {
        key: value
        for key, value in {**record, "report": filename}.items()
        if key not in {"runtime", "command"}
    }


def parallel(work, jobs, function):
    results = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for future in as_completed([pool.submit(function, *item) for item in work]):
            value = future.result()
            results.append(value)
            print(json.dumps(value, ensure_ascii=False), flush=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--condition", choices=["with_SG", "without_SG"], default="with_SG"
    )
    parser.add_argument("--tasks", nargs="+", metavar="TASK_ID")
    parser.add_argument("--indices", nargs="+", type=int)
    parser.add_argument(
        "--build",
        action="store_true",
        help="Build each selected V4 task image before controls",
    )
    parser.add_argument(
        "--controls", nargs="+", choices=CONTROLS, default=list(CONTROLS)
    )
    parser.add_argument(
        "--variants",
        nargs="+",
        type=int,
        help="Default: each fixture's declared VARIANTS",
    )
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.jobs < 1 or (
        args.variants is not None and len(set(args.variants)) != len(args.variants)
    ):
        parser.error("--jobs must be positive and --variants must be unique")
    try:
        tasks = selected_tasks(args.condition, args.tasks, args.indices)
    except (ValueError, KeyError) as exc:
        parser.error(str(exc))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    report = (
        args.report or ROOT / "validation/docker" / f"controls-{args.condition}-{stamp}"
    ).resolve()
    report.mkdir(parents=True, exist_ok=True)
    builds = (
        parallel([(task, meta, report) for task, meta in tasks], args.jobs, build_task)
        if args.build
        else []
    )
    build_failures = {row["task_id"] for row in builds if not row["passed"]}
    work = [
        (task, meta, control, report, args.variants)
        for task, meta in tasks
        if task.name not in build_failures
        for control in args.controls
    ]
    controls = parallel(work, args.jobs, run_control)
    summary = {
        "schema": "patchbench.control-regression.1",
        "kind": "verifier_regression_control",
        "agent_rollout": False,
        "condition": args.condition,
        "created_at_utc": stamp,
        "task_count": len(tasks),
        "requested_controls": args.controls,
        "requested_variants": args.variants,
        "builds": builds,
        "controls": sorted(
            controls, key=lambda row: (row["case_index"], row["control"])
        ),
        "passed": not build_failures
        and bool(controls)
        and all(row["passed"] for row in controls),
    }
    write_json(report / "summary.json", summary)
    print(
        json.dumps(
            {
                "passed": summary["passed"],
                "summary": str(report / "summary.json"),
                "task_count": len(tasks),
                "control_count": len(controls),
                "agent_rollout": False,
            }
        )
    )
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
