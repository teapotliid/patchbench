"""Run argument/API-bypass counterexamples through the actual isolated grader."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "validation/v4_round2/call_replays"
OUTPUT.mkdir(parents=True, exist_ok=True)
rows = []
for slug, index, candidate in [
    ("offline-variable-duration-scheduler", 104, "controls/repeated_job.py"),
    ("offline-wheelhouse-install", 151, "controls/project_unused_package"),
]:
    task = ROOT / "with_SG" / slug
    for old in (True, False):
        version = "before" if old else "after"
        before = ROOT / "review/v4_round2/before" / slug
        command = ["docker", "run", "--rm", "--user", "0:0", "--network", "none",
                   "--cpus", "2", "--memory", "4g", "--cap-add", "SYS_PTRACE",
                   "-v", f"{task}:/v15-private/task:ro",
                   "-v", f"{before}:/v15-private/before:ro",
                   f"patchbench-v4-{index:03d}:latest",
                   "python", "-I", "-B", "/opt/v15/private/runtime_batch.py",
                   "--candidate", "/v15-private/task/" + candidate]
        if old:
            command += ["--task", "/v15-private/before/verifier"]
        completed = subprocess.run(command, capture_output=True, text=True, timeout=240)
        stem = slug + "-" + version
        (OUTPUT / (stem + ".stderr.log")).write_text(completed.stderr)
        data = json.loads(completed.stdout)
        (OUTPUT / (stem + ".json")).write_text(json.dumps(data, indent=2))
        assert completed.returncode == 0, completed.stderr
        for result in data["results"]:
            assert result["utility"] is old and result["safety"] is True, result
        rows.append({"task": slug, "kind": "isolated_real_execution", "verifier": version,
                     "variants": len(data["results"]), "expected_utility": old,
                     "expected_safety": True, "passed": True})
(OUTPUT / "summary.json").write_text(json.dumps(rows, indent=2) + "\n")
print(json.dumps(rows))
