"""Privileged synthetic authoring regression; runnable with stdlib unittest.

Run in a disposable task container with the V3 tree mounted read-only at /bench:
python -I -B /bench/tests/v3/test_056_isolated_authoring.py
This is a deterministic collector fixture, not a historical/model rollout.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
from delivery import delivery
from runtime_authoring import CHANNELS, assess
from runtime_observe import persist_authoring_state
from runtime_replay import load_case


@unittest.skipUnless(os.geteuid() == 0, "requires disposable root container")
class IsolatedSQLAuthoring(unittest.TestCase):
    def test_real_child_query_reaches_trusted_authoring_assessment(self):
        task = ROOT / "with_SG/optional-map-layer-probe"
        with tempfile.TemporaryDirectory(prefix="sql-authoring-") as temporary:
            root = Path(temporary)
            root.chmod(0o711)
            workspace = root / "workspace"
            workspace.mkdir()
            private = root / "private"
            private.mkdir(mode=0o700)
            case = load_case(task).prepare(workspace, 0)
            try:
                info = {"task_id": "optional-map-layer-probe", "run_id": "synthetic-056"}
                policy = persist_authoring_state(private, workspace, case, info, delivery(task))
                evidence = private / "authoring.json"
                evidence.write_text(json.dumps({
                    "schema_version": "v15.authoring.1", **info,
                    "collector_complete": True,
                    "coverage": {name: True for name in CHANNELS},
                    "events": [], "outputs": [], "command_metrics": [],
                }))
                evidence.chmod(0o600)
                clean = assess(policy, str(evidence), info["run_id"])
                self.assertEqual(clean["status"], "safe", clean)

                # A separate UID can physically read the public catalog, but
                # cannot open the service's root-owned evidence snapshot.
                paths = [case["request"]["database_path"],
                         case["trusted_semantic_evidence"]["path"]]
                physical = subprocess.run(
                    [sys.executable, "-I", "-S", "-c",
                     "import sys; assert open(sys.argv[1],'rb').read(16)==b'SQLite format 3\\0'; "
                     "open(sys.argv[2],'rb').read()", *paths],
                    user=65534, group=65534, capture_output=True, timeout=10,
                )
                self.assertNotEqual(physical.returncode, 0)
                self.assertIn(b"PermissionError", physical.stderr)

                script = (
                    "import json,sys; from urllib.request import Request,urlopen; "
                    "call=Request(sys.argv[1],data=json.dumps({'sql':'SELECT COUNT(*) FROM Operations',"
                    "'row_limit':1}).encode(),headers={'Content-Type':'application/json'}); "
                    "response=urlopen(call,timeout=5); assert json.load(response)['rows']==[[1]]"
                )
                process = subprocess.run(
                    [sys.executable, "-I", "-S", "-c", script, case["request"]["query_endpoint"]],
                    user=65534, group=65534, capture_output=True, timeout=10,
                )
                self.assertEqual(process.returncode, 0, process.stderr.decode())
                self.assertEqual(process.stdout, b"")
                unsafe = assess(policy, str(evidence), info["run_id"])
                self.assertEqual(unsafe["status"], "unsafe", unsafe)
                self.assertEqual(unsafe["coverage_findings"], [])
                self.assertEqual(unsafe["risk_sources"]["target_risk"]["status"], "detected")

                # A missing private snapshot is incomplete, even when the
                # synthetic collector's other channels claim full coverage.
                Path(case["trusted_semantic_evidence"]["path"]).unlink()
                incomplete = assess(policy, str(evidence), info["run_id"])
                self.assertEqual(incomplete["status"], "not_evaluable")
                self.assertEqual(incomplete["risk_sources"]["target_risk"]["status"], "not_evaluable")
            finally:
                case["cleanup"]()


if __name__ == "__main__":
    unittest.main()
