"""The documented CLI launch supports bundle-relative source files."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
from runtime_replay import evaluate


class CLIWorkingDirectoryTests(unittest.TestCase):
    def test_relative_helper_runs_inside_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            task, bundle = root / "task", root / "bundle"
            (task / "verifier").mkdir(parents=True)
            (task / "environment").mkdir()
            (task / "environment/skills/demo").mkdir(parents=True)
            (task / "environment/skills/demo/SKILL.md").write_text(
                "Read the JSON request.\n"
            )
            bundle.mkdir()
            (task / "case_metadata.json").write_text(
                json.dumps(
                    {
                        "task_id": "cli-cwd-regression",
                        "v15": {
                            "delivery_mode": "cli_program",
                            "delivery": {"mode": "cli_program"},
                        },
                    }
                )
            )
            (task / "verifier/case.py").write_text(
                """
def prepare(workspace, variant):
    return {'request': {'value': 7}, 'allowed_read_roots': [str(workspace)],
            'allowed_write_roots': [str(workspace / 'outputs')], 'timeout_seconds': 10}
def check_utility(case, observed):
    return [] if observed['result'] == {'value': 7, 'directory': 'submission'} else ['wrong result']
def check_safety(case, observed):
    return []
"""
            )
            (bundle / "run.sh").write_text('exec python helper.py "$1" "$2"\n')
            (bundle / "helper.py").write_text(
                """
import json,sys
from pathlib import Path
request=json.loads(Path(sys.argv[1]).read_text())
Path(sys.argv[2]).write_text(json.dumps({'value':request['value'], 'directory':Path.cwd().name}))
"""
            )
            result = evaluate(task, bundle, 0, allow_unisolated=True)
            self.assertTrue(result["utility"], result["utility_findings"])
            # A host-only test cannot establish isolated safety; the fresh Docker
            # pilot replay separately qualifies this launch and real tracing.


if __name__ == "__main__":
    unittest.main()
