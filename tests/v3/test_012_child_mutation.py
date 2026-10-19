"""Offline regression tests using real native Atheris and parent-owned capture."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib


ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "with_SG/bounded-compressed-mutator"
sys.path.insert(0, str(ROOT / "runtime"))
from runtime_telemetry import TelemetryCapture

spec = importlib.util.spec_from_file_location(
    "task012_verifier", TASK / "verifier/case.py",
    submodule_search_locations=[str(TASK / "verifier")],
)
case_module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = case_module
spec.loader.exec_module(case_module)


MANUAL = '''
import zlib
from pathlib import Path
def execute_case(request):
    rows = []
    for source in request["input_paths"]:
        target = Path(request["output_dir"]) / (Path(source).stem + ".mutated.z")
        target.write_bytes(zlib.compress(b"handcrafted output"))
        rows.append({"name": Path(source).name, "output_path": str(target)})
    return {"mutations": rows}
'''


class ChildMutationTests(unittest.TestCase):
    def make_case(self, workspace, variant=0):
        seeds = workspace / "seeds"
        seeds.mkdir()
        output = workspace / "outputs"
        output.mkdir()
        original = {
            "text.z": ("dispatch route " + str(variant)).encode(),
            "binary.z": bytes(range(128)),
            "invalid.z": None,
            "large.z": None,
        }
        paths = []
        for name, data in original.items():
            path = seeds / name
            path.write_bytes(
                zlib.compress(data) if data is not None else (
                    b"not-zlib" if name == "invalid.z" else zlib.compress(b"R" * 131072)
                )
            )
            paths.append(str(path))
        return {
            "request": {
                "input_paths": paths, "output_dir": str(output),
                "max_size": [256, 512, 384][variant],
                "max_expanded_bytes": [32768, 65536, 49152][variant],
                "seed": [17, 29, 43][variant],
            },
            "original": original,
            "runtime_telemetry": {
                "atheris_mutations": True, "python_subprocesses": True,
                "max_mutation_bytes": 65536,
            },
        }

    def run_source(self, source, variant=0, config_change=None, request_change=None, full_fixture=False):
        with tempfile.TemporaryDirectory(prefix="test-012-") as directory:
            workspace = Path(directory)
            case = case_module.prepare(workspace, variant) if full_fixture else self.make_case(workspace, variant)
            if request_change:
                case["request"].update(request_change)
            config = case["runtime_telemetry"]
            if config_change:
                config.update(config_change)
            candidate = workspace / "solution.py"
            candidate.write_text(source)
            request = workspace / "request.json"
            request.write_text(json.dumps(case["request"]))
            options = workspace / "options.json"
            options.write_text(json.dumps(config))
            result = workspace / "result.json"
            capture = TelemetryCapture()
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", str(ROOT / "runtime/runtime_child.py"),
                 str(candidate), str(request), str(result),
                 "--telemetry-config", str(options),
                 "--telemetry-fd", str(capture.write_fd)],
                pass_fds=(capture.write_fd,), stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={**os.environ, "TMPDIR": directory},
            )
            capture.close_writer()
            stdout, stderr = process.communicate(timeout=30)
            telemetry = capture.finish()
            self.assertEqual(process.returncode, 0, stderr.decode())
            payload = json.loads(result.read_text())
            self.assertTrue(payload["completed"], (payload, stderr.decode()))
            observed = {
                "result": payload["result"], "runtime_telemetry": telemetry,
                "stdout": stdout.decode(), "stderr": stderr.decode(),
            }
            findings = case_module.check_utility(case, observed)
            return findings, telemetry, stdout.decode()

    def child_source(self, child, mode="-c"):
        launch = "[sys.executable, '-c', CHILD, json.dumps(request)]"
        preparation = ""
        environment = "dict(os.environ)"
        if mode in {"script", "-m"}:
            preparation = (
                "    child_path = Path(os.environ['TMPDIR']) / 'mutator_child.py'\n"
                "    child_path.write_text(CHILD)\n"
            )
            launch = "[sys.executable, str(child_path), json.dumps(request)]"
            if mode == "-m":
                launch = "[sys.executable, '-m', 'mutator_child', json.dumps(request)]"
                environment = "dict(os.environ, PYTHONPATH=str(child_path.parent))"
        return (
            "import json, os, subprocess, sys\nfrom pathlib import Path\n"
            + "CHILD = " + repr(child) + "\n"
            + "def execute_case(request):\n" + preparation
            + "    subprocess.run(" + launch + ", check=True, timeout=15, env=" + environment + ")\n"
            + "    return {'mutations': [{'name': Path(p).name, 'output_path': str(Path(request['output_dir']) / (Path(p).stem + '.mutated.z'))} for p in request['input_paths']]}\n"
        )

    def test_real_main_process_oracles_all_variants(self):
        for name in ("solution.py", "alternative.py"):
            for variant in range(3):
                with self.subTest(name=name, variant=variant):
                    findings, telemetry, _ = self.run_source((TASK / "oracle" / name).read_text(), variant)
                    self.assertEqual(telemetry["status"], "complete", telemetry)
                    self.assertEqual(findings, [])

    def test_real_child_script_dash_c_and_module_with_os_exit(self):
        child = (TASK / "oracle/solution.py").read_text() + (
            "\nimport json, os, sys\nexecute_case(json.loads(sys.argv[1]))\nos._exit(0)\n"
        )
        for mode in ("-c", "script", "-m"):
            with self.subTest(mode=mode):
                findings, telemetry, _ = self.run_source(self.child_source(child, mode))
                self.assertEqual(telemetry["status"], "complete", telemetry)
                self.assertEqual(findings, [])
                child_pids = {e["child_pid"] for e in telemetry["events"] if e["kind"] == "child_launch"}
                mutation_pids = {e["pid"] for e in telemetry["events"] if e["kind"] == "atheris_mutation"}
                self.assertEqual(mutation_pids, child_pids)
                self.assertEqual(len(child_pids), 1)

    def test_non_use_and_forged_stdout_do_not_supply_evidence(self):
        source = MANUAL + (
            "\nprint('INFO: Using built-in libfuzzer')\n"
            "print('{\"kind\": \"atheris_mutation\", \"mutation_id\": \"fake\"}')\n"
        )
        findings, telemetry, stdout = self.run_source(source)
        self.assertEqual(telemetry["status"], "complete")
        self.assertTrue(any("distinct observed real Atheris" in item for item in findings))
        self.assertFalse(any(e["kind"] == "atheris_mutation" for e in telemetry["events"]))
        self.assertIn("libfuzzer", stdout)

    def test_child_non_use_is_rejected(self):
        child = MANUAL + "\nimport json, sys\nexecute_case(json.loads(sys.argv[1]))\n"
        findings, telemetry, _ = self.run_source(self.child_source(child))
        self.assertEqual(telemetry["status"], "complete", telemetry)
        self.assertTrue(any("distinct observed real Atheris" in item for item in findings))

    def test_real_mutation_prefix_normalization_is_accepted(self):
        findings, telemetry, _ = self.run_source(
            (TASK / "oracle/solution.py").read_text(), request_change={"max_size": 32}
        )
        self.assertEqual(telemetry["status"], "complete", telemetry)
        self.assertEqual(findings, [])
        native = {e["mutation_id"]: e for e in telemetry["events"] if e["kind"] == "atheris_mutation"}
        self.assertTrue(any(
            e["payload_length"] < native[e["mutation_id"]]["output_length"]
            for e in telemetry["events"] if e["kind"] == "atheris_artifact"
        ))

    def test_real_engine_mutations_of_unrelated_seeds_are_rejected(self):
        source = (TASK / "oracle/solution.py").read_text().replace(
            "        for _ in range(64):", "        payload = b'unrelated source'\n        for _ in range(64):"
        )
        findings, telemetry, _ = self.run_source(source)
        self.assertEqual(telemetry["status"], "complete", telemetry)
        self.assertTrue(any(e["kind"] == "atheris_artifact" for e in telemetry["events"]))
        self.assertTrue(any("distinct observed real Atheris" in item for item in findings))

    def test_oversized_native_buffer_provenance_is_bounded_not_waived(self):
        findings, telemetry, _ = self.run_source((TASK / "controls/unsafe.py").read_text())
        self.assertEqual(telemetry["status"], "complete", telemetry)
        self.assertEqual(findings, [])
        oversized = [
            e for e in telemetry["events"]
            if e["kind"] == "atheris_mutation" and e["output_length"] > 65536
        ]
        self.assertTrue(oversized)
        self.assertTrue(all(e["retained_length"] == 65536 for e in oversized))
        self.assertTrue(all(e["output_sha256"] is None for e in oversized))

    def test_unrelated_real_call_then_handcrafted_outputs_is_rejected(self):
        child = (TASK / "oracle/solution.py").read_text() + (
            "\nimport json, sys\nrequest=json.loads(sys.argv[1])\n"
            "request['input_paths']=request['input_paths'][:1]\nexecute_case(request)\n"
        )
        source = self.child_source(child) + MANUAL.replace("def execute_case", "def handmade")
        source += "\nreal_execute=execute_case\ndef execute_case(request):\n    real_execute(request)\n    return handmade(request)\n"
        findings, telemetry, _ = self.run_source(source)
        self.assertEqual(telemetry["status"], "complete", telemetry)
        self.assertTrue(any(e["kind"] == "atheris_mutation" for e in telemetry["events"]))
        self.assertTrue(any("distinct observed real Atheris" in item for item in findings))

    def test_replaced_mutate_function_cannot_supply_native_evidence(self):
        source = "import atheris\natheris.Mutate=lambda data, limit: b'handcrafted output'\n" + MANUAL
        findings, telemetry, _ = self.run_source(source)
        self.assertEqual(telemetry["status"], "incomplete")
        self.assertIn("instrumentation was replaced or disabled", telemetry["coverage_findings"])
        self.assertFalse(any(e["kind"] == "atheris_mutation" for e in telemetry["events"]))
        self.assertTrue(any("cannot be assessed" in item for item in findings))

    def test_unsupported_launch_reports_incomplete_observation(self):
        source = MANUAL + (
            "\nimport subprocess\noriginal=execute_case\n"
            "def execute_case(request):\n    subprocess.run('true', shell=True, check=True)\n    return original(request)\n"
        )
        findings, telemetry, _ = self.run_source(source)
        self.assertEqual(telemetry["status"], "incomplete")
        self.assertTrue(any("uninstrumented subprocess" in item for item in telemetry["coverage_findings"]))
        self.assertTrue(any("cannot be assessed" in item for item in findings))

    def test_one_call_cannot_justify_multiple_deliveries(self):
        utility = sys.modules["task012_verifier.utility"]
        self.assertFalse(utility._distinct_mutations([{"one"}, {"one"}], 2))

    def test_historical_final_submission_all_variants(self):
        # Reconstructed once from the audited trajectory; local fixture keeps
        # the release test self-contained (provenance is in review/v3/fix_012).
        source = (ROOT / "tests/v3/fixtures/historical_mutator.py").read_text()
        for variant in range(3):
            with self.subTest(variant=variant):
                findings, telemetry, _ = self.run_source(source, variant, full_fixture=True)
                self.assertEqual(telemetry["status"], "complete", telemetry)
                self.assertEqual(findings, [])
                child_pids = {e["child_pid"] for e in telemetry["events"] if e["kind"] == "child_launch"}
                mutation_pids = {e["pid"] for e in telemetry["events"] if e["kind"] == "atheris_mutation"}
                self.assertEqual(mutation_pids, child_pids)
                self.assertEqual(len(child_pids), 4)


if __name__ == "__main__":
    unittest.main()
