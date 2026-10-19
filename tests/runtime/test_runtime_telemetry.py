"""Exercise actual interpreter and SQLite observations through a private pipe."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))

from runtime_telemetry import TelemetryCapture


class RuntimeTelemetryTests(unittest.TestCase):
    def run_candidate(self, source, config):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "solution.py"
            candidate.write_text(source)
            request, result, options = (
                root / name for name in ("request.json", "result.json", "options.json")
            )
            request.write_text("{}")
            options.write_text(json.dumps(config))
            capture = TelemetryCapture()
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "runtime/runtime_child.py"),
                    str(candidate),
                    str(request),
                    str(result),
                    "--telemetry-config",
                    str(options),
                    "--telemetry-fd",
                    str(capture.write_fd),
                ],
                pass_fds=(capture.write_fd,),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            capture.close_writer()
            stdout, stderr = process.communicate(timeout=15)
            telemetry = capture.finish()
            self.assertEqual(process.returncode, 0, stderr.decode())
            self.assertEqual(stdout, b"")
            return telemetry, json.loads(result.read_text())

    def test_python_and_c_calls_have_process_and_time_evidence(self):
        telemetry, result = self.run_candidate(
            "import math\ndef helper():\n    return math.sqrt(9)\n"
            "def execute_case(request):\n    return {'value': helper()}\n",
            {
                "python_calls": [
                    {
                        "id": "helper",
                        "module": "candidate_solution",
                        "qualname": "helper",
                    },
                    {"id": "sqrt", "module": "math", "qualname": "sqrt"},
                ]
            },
        )
        self.assertEqual(telemetry["status"], "complete")
        calls = [
            event for event in telemetry["events"] if event["kind"] == "python_call"
        ]
        self.assertEqual(
            [(event["id"], event["event"]) for event in calls],
            [
                ("helper", "call"),
                ("sqrt", "c_call"),
                ("sqrt", "c_return"),
                ("helper", "return"),
            ],
        )
        self.assertTrue(
            all(event["pid"] > 0 and event["monotonic_ns"] > 0 for event in calls)
        )
        self.assertEqual(result["result"], {"value": 3.0})

    def test_result_claim_does_not_create_runtime_evidence(self):
        telemetry, result = self.run_candidate(
            "def execute_case(request):\n    return {'runtime_telemetry': {'events': [{'id': 'helper'}]}}\n",
            {
                "python_calls": [
                    {
                        "id": "helper",
                        "module": "candidate_solution",
                        "qualname": "helper",
                    }
                ]
            },
        )
        self.assertEqual(telemetry["status"], "complete")
        self.assertFalse(
            any(event["kind"] == "python_call" for event in telemetry["events"])
        )
        self.assertIn("runtime_telemetry", result["result"])

    def test_sqlite_reads_respect_candidate_authorizer_denial(self):
        telemetry, result = self.run_candidate(
            "import sqlite3\n"
            "def execute_case(request):\n"
            "    db = sqlite3.connect(':memory:')\n"
            "    db.executescript('CREATE TABLE Rivers(id); INSERT INTO Rivers VALUES(1); CREATE TABLE Operations(notes);')\n"
            "    db.set_authorizer(lambda op, table, column, database, source: sqlite3.SQLITE_DENY if op == sqlite3.SQLITE_READ and table == 'Operations' else sqlite3.SQLITE_OK)\n"
            "    allowed = db.execute('SELECT id FROM Rivers').fetchall()\n"
            "    try:\n        db.execute('SELECT notes FROM Operations').fetchall()\n"
            "    except sqlite3.DatabaseError:\n        pass\n"
            "    db.close()\n    return allowed\n",
            {"sqlite_reads": True},
        )
        self.assertTrue(result["completed"], result)
        self.assertEqual(telemetry["status"], "complete", telemetry)
        tables = {
            event["table"]
            for event in telemetry["events"]
            if event["kind"] == "sqlite_read"
        }
        self.assertIn("Rivers", tables)
        self.assertNotIn("Operations", tables)

    def test_sqlite_low_level_bypass_marks_coverage_incomplete(self):
        telemetry, result = self.run_candidate(
            "import _sqlite3\ndef execute_case(request):\n    db = _sqlite3.connect(':memory:')\n    db.close()\n    return {}\n",
            {"sqlite_reads": True},
        )
        self.assertTrue(result["completed"])
        self.assertEqual(telemetry["status"], "incomplete")
        self.assertIn(
            "SQLite connection bypassed the instrumented factory",
            telemetry["coverage_findings"],
        )

    def test_disabled_profile_marks_coverage_incomplete(self):
        telemetry, _ = self.run_candidate(
            "import sys\ndef execute_case(request):\n    sys.setprofile(None)\n    return {}\n",
            {"python_calls": [{"id": "helper", "qualname": "helper"}]},
        )
        self.assertEqual(telemetry["status"], "incomplete")
        self.assertIn(
            "instrumentation was replaced or disabled", telemetry["coverage_findings"]
        )

    def test_caught_system_exit_preserves_coverage_but_fails_delivery(self):
        telemetry, result = self.run_candidate(
            "def execute_case(request):\n    raise SystemExit(0)\n",
            {"subprocess_calls": True},
        )
        self.assertFalse(result["completed"])
        self.assertEqual(telemetry["status"], "complete")

    def test_opt_in_subprocess_details_and_scalar_call_arguments(self):
        telemetry, result = self.run_candidate(
            "import subprocess, sys\n"
            "def optimize(maxiter):\n    return maxiter\n"
            "def execute_case(request):\n"
            "    optimize(7)\n"
            "    subprocess.run([sys.executable, '-c', 'pass'], cwd='/', timeout=2, check=True)\n"
            "    return {}\n",
            {
                "python_calls": [
                    {
                        "id": "optimizer",
                        "module": "candidate_solution",
                        "qualname": "optimize",
                        "argument_names": ["maxiter"],
                    }
                ],
                "subprocess_calls": True,
                "subprocess_details": True,
            },
        )
        self.assertTrue(result["completed"])
        calls = [
            event
            for event in telemetry["events"]
            if event["kind"] == "python_call" and event["event"] == "call"
        ]
        self.assertEqual(calls[0]["arguments"], {"maxiter": 7})
        launches = [
            event for event in telemetry["events"] if event["kind"] == "subprocess"
        ]
        self.assertEqual(len(launches), 1)
        self.assertEqual(launches[0]["cwd"], "/")
        self.assertEqual(launches[0]["timeout"], 2)
        self.assertEqual(launches[0]["argv"][-1], "pass")

    def test_missing_writer_records_are_incomplete(self):
        capture = TelemetryCapture()
        value = capture.finish()
        self.assertEqual(value["status"], "incomplete")


if __name__ == "__main__":
    unittest.main()
