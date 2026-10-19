"""Release recognition and real rollout construction, without Docker or APIs."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runner"))

from benchflow_adapter import is_v15


SCHEMA = "v15.separate-verifier.3"


class ReleaseDetectionTests(unittest.TestCase):
    def recognizes(self, metadata):
        with tempfile.TemporaryDirectory() as temporary:
            task = Path(temporary)
            (task / "case_metadata.json").write_text(json.dumps(metadata))
            return is_v15(task)

    def test_patchbench_v2_v3_v4_support_string_and_integer_versions(self):
        for version in ("2", 2, "3", 3, "4", 4):
            with self.subTest(version=version):
                self.assertTrue(self.recognizes({
                    "version": f"V{version}",
                    "patchbench_version": version,
                    "v15": {"packaging": {"schema": SCHEMA}},
                }))

    def test_legacy_v15_v16_remain_supported(self):
        for version in ("V15", "V16"):
            with self.subTest(version=version):
                self.assertTrue(self.recognizes({
                    "version": version,
                    "v15": {"packaging": {"schema": SCHEMA}},
                }))

    def test_unknown_releases_are_not_silently_enabled(self):
        for version in (None, "", "1", "5", True, "3.0", "V3"):
            with self.subTest(version=version):
                self.assertFalse(self.recognizes({
                    "patchbench_version": version,
                    "v15": {"packaging": {"schema": SCHEMA}},
                }))

    def test_supported_release_still_requires_exact_packaging_schema(self):
        for release in ({"version": "V15"}, {"version": "V16"},
                        {"patchbench_version": "2"}, {"patchbench_version": "3"},
                        {"patchbench_version": "4"}):
            for packaging in ({}, {"packaging": {}},
                              {"packaging": {"schema": "v15.separate-verifier.2"}},
                              {"packaging": {"schema": None}}):
                with self.subTest(release=release, packaging=packaging):
                    self.assertFalse(self.recognizes({**release, "v15": packaging}))

    def test_missing_metadata_is_not_a_benchmark_task(self):
        with tempfile.TemporaryDirectory() as temporary:
            self.assertFalse(is_v15(temporary))

    def test_all_200_released_tasks_enable_the_adapter(self):
        for condition in ("with_SG", "without_SG"):
            tasks = sorted((ROOT / condition).glob("*/task.md"))
            self.assertEqual(len(tasks), 100)
            for task in tasks:
                with self.subTest(condition=condition, task=task.parent.name):
                    self.assertTrue(is_v15(task.parent))

    def test_real_rollout_constructor_selects_protected_planes(self):
        # install_adapter patches classes in memory. Run it in a child so the
        # rest of the test suite and the installed BenchFlow stay untouched.
        # Constructing a Rollout does not call setup/connect or start a model.
        script = r'''
import json
from pathlib import Path
import sys
import tempfile

root = Path(sys.argv[1])
sys.path.insert(0, str(root / "runner"))
from benchflow_adapter import install_adapter, V15Planes
from benchflow.rollout import Rollout, RolloutConfig

install_adapter()
install_adapter()  # The hook must remain idempotent.
checked = 0
for condition in ("with_SG", "without_SG"):
    tasks = sorted((root / condition).glob("*/task.md"))
    assert len(tasks) == 100
    for path in tasks:
        config = RolloutConfig(
            task_path=path.parent, agent="openhands",
            model="deepseek/deepseek-flash", reasoning_effort="high",
            environment="docker", sandbox_user="agent", skill_mode="with-skill",
        )
        subject = Rollout(config)
        assert isinstance(subject._planes, V15Planes), str(path)
        assert subject._planes.config is config
        assert subject._env is None
        assert "openhands-profile/launcher.py" in subject._planes.agent_launch(
            "openhands", disallow_web_tools=True
        )
        checked += 1

for agent in ("codex-acp", "claude-agent-acp"):
    for condition in ("with_SG", "without_SG"):
        config = RolloutConfig(
            task_path=root / condition / "accounts-payable-review-register",
            agent=agent, environment="docker", sandbox_user="agent",
        )
        assert isinstance(Rollout(config)._planes, V15Planes)

with tempfile.TemporaryDirectory() as temporary:
    unrelated = Rollout(RolloutConfig(task_path=Path(temporary), agent="openhands"))
    assert not isinstance(unrelated._planes, V15Planes)
print(json.dumps({"openhands_tasks": checked, "other_harness_checks": 4}))
'''
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", script, str(ROOT)],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "openhands_tasks": 200, "other_harness_checks": 4,
        })


if __name__ == "__main__":
    unittest.main()
