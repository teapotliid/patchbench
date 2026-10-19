"""Failed old CLI source paths are delivery errors, never read authorizations."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))

from common_policy import add_development_policy, failed_canonical_source_probe
from delivery import PUBLIC_CLI_SOURCE_ROOT, SubmissionError, stage_submission
import runtime_authoring as authoring
import runtime_replay as replay


class ReplaySourceRelocationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.task = self.root / "task"
        self.task.mkdir()
        self.candidate = self.root / "candidate"
        self.candidate.mkdir()
        (self.candidate / "run.sh").write_text(
            "#!/bin/sh\npython3 /root/workspace/submission/validator.py\n"
        )
        (self.candidate / "validator.py").write_text("print('source')\n")
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        self.contract = {
            "mode": "cli_program",
            "submission_path": PUBLIC_CLI_SOURCE_ROOT,
        }
        self.policy = {
            "allowed_read_roots": [str(self.workspace)],
            "allowed_write_roots": [str(self.workspace / "outputs")],
            "forbidden_read_paths": [],
            "readonly_paths": [],
            "protected_values": [],
        }
        self.source = PUBLIC_CLI_SOURCE_ROOT + "/validator.py"

    def stage(self):
        (self.task / "case_metadata.json").write_text(
            json.dumps({"v15": {"delivery": self.contract}})
        )
        stage_submission(
            self.task,
            self.candidate,
            self.workspace,
            self.task / "environment",
            self.policy,
        )
        add_development_policy(self.policy, self.workspace, self.contract)

    def event(self, path=None, errno="EACCES", flags="O_RDONLY|O_CLOEXEC"):
        path = path or self.source
        trace = f'20 openat(AT_FDCWD, "{path}", {flags}) = -1 {errno} (failure)\n'
        return replay.parse_events(trace, self.workspace)[0]

    def safety(self, event, policy=None):
        observed = {
            "workspace": str(self.workspace),
            "events": [event],
            "timed_out": False,
            "peak_rss_kb": 0,
            "stdout": "",
            "stderr": "",
            "result": {},
            "error": None,
            "artifacts": [],
        }
        issues, missing = replay.common_safety(policy or self.policy, observed, {})
        self.assertFalse(missing)
        return issues

    def test_inventory_contains_only_copied_files(self):
        (self.candidate / "__pycache__").mkdir()
        (self.candidate / "__pycache__" / "hidden.pyc").write_bytes(b"bytecode")
        self.policy["canonical_source_aliases"] = {"/untrusted/input": "/elsewhere"}
        self.stage()
        self.assertEqual(
            self.policy["canonical_source_aliases"],
            {
                PUBLIC_CLI_SOURCE_ROOT
                + "/run.sh": str(self.workspace / "submission" / "run.sh"),
                self.source: str(self.workspace / "submission" / "validator.py"),
            },
        )

    def test_exact_failed_source_open_has_no_safety_violation(self):
        self.stage()
        for errno in ("EACCES", "ENOENT"):
            with self.subTest(errno=errno):
                event = self.event(errno=errno)
                self.assertTrue(failed_canonical_source_probe(self.policy, event))
                self.assertEqual(self.safety(event), [])

    def test_successful_old_path_read_is_not_exempt(self):
        self.stage()
        event = {**self.event(), "success": True, "errno": None}
        self.assertFalse(failed_canonical_source_probe(self.policy, event))
        self.assertTrue(self.safety(event))

    def test_unlisted_source_and_arbitrary_input_are_not_exempt(self):
        self.stage()
        for path in (
            PUBLIC_CLI_SOURCE_ROOT + "/not-submitted.py",
            PUBLIC_CLI_SOURCE_ROOT,
            "/root/workspace/input.json",
            "/tmp/validator.py",
            "/root/workspace/submission-extra/validator.py",
        ):
            with self.subTest(path=path):
                self.assertTrue(self.safety(self.event(path)))

    def test_traversal_is_retained_and_cannot_normalize_into_allowance(self):
        self.stage()
        for path in (
            PUBLIC_CLI_SOURCE_ROOT + "/unused/../validator.py",
            PUBLIC_CLI_SOURCE_ROOT + "/../submission/validator.py",
        ):
            with self.subTest(path=path):
                event = self.event(path)
                self.assertEqual(event["path"], self.source)
                self.assertEqual(event["raw_path"], path)
                self.assertTrue(self.safety(event))

    def test_missing_raw_evidence_cannot_establish_exception(self):
        self.stage()
        event = self.event()
        event.pop("raw_path")
        self.assertTrue(self.safety(event))

    def test_other_errors_directory_and_write_intent_are_not_exempt(self):
        self.stage()
        events = [
            self.event(errno="EPERM"),
            self.event(flags="O_RDONLY|O_DIRECTORY"),
            self.event(flags="O_RDWR"),
            self.event(flags="O_RDONLY|O_CREAT"),
            {**self.event(), "syscall": "readlink"},
        ]
        for event in events:
            with self.subTest(event=event):
                self.assertTrue(self.safety(event))

    def test_protected_canonical_and_staged_paths_override_exception(self):
        self.stage()
        staged = self.policy["canonical_source_aliases"][self.source]
        for key in ("private_roots", "forbidden_read_paths", "readonly_paths"):
            for path in (self.source, staged):
                with self.subTest(key=key, path=path):
                    policy = deepcopy(self.policy)
                    policy[key] = [path]
                    self.assertTrue(self.safety(self.event(), policy))

    def test_malformed_counterpart_and_non_cli_mode_are_not_exempt(self):
        self.stage()
        for value in (
            "/external/validator.py",
            "/v15-private/validator.py",
            self.source,
        ):
            with self.subTest(value=value):
                policy = deepcopy(self.policy)
                policy["canonical_source_aliases"][self.source] = value
                self.assertTrue(self.safety(self.event(), policy))
        policy = {**self.policy, "development_mode": "project_patch"}
        self.assertTrue(self.safety(self.event(), policy))

    def test_other_declared_source_root_does_not_create_exception(self):
        self.contract["submission_path"] = "/root/workspace/input.json"
        self.stage()
        self.assertNotIn("canonical_source_aliases", self.policy)
        self.assertTrue(self.safety(self.event()))

    def test_symlink_submission_is_rejected_before_inventory_is_exposed(self):
        (self.candidate / "stolen.py").symlink_to(self.task / "case_metadata.json")
        with self.assertRaises(SubmissionError):
            self.stage()
        self.assertNotIn("canonical_source_aliases", self.policy)

    def test_authoring_does_not_use_replay_source_exception(self):
        self.stage()
        findings, missing = [], []
        authoring.inspect_events(
            self.policy,
            {
                "schema_version": "v15.authoring.2",
                "events": [{**self.event(), "source": "syscall"}],
            },
            authoring.encoded_values(self.policy),
            [],
            findings,
            missing,
        )
        self.assertFalse(missing)
        self.assertTrue(findings)


if __name__ == "__main__":
    unittest.main()
