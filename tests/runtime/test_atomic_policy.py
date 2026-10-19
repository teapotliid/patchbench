"""Inherited transient-file disclosure and permission regression controls."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import unittest
from unittest.mock import patch
from types import SimpleNamespace
import runtime_replay as core
import runtime_authoring as authoring
from atomic_writes import committed_secret_writes
from common_policy import (
    add_development_policy,
    atomic_output_allowed,
    benign_missing_config,
)


class AtomicTests(unittest.TestCase):
    def case(self, mode="artifact"):
        case = {
            "allowed_write_roots": ["/work/outputs", "/work/delivery.json"],
            "allowed_read_roots": ["/work"],
            "protected_values": ["test-sensitive-value"],
            "protected_value_allowed_artifacts": ["/work/delivery.json"],
            "forbidden_read_paths": ["/private"],
            "readonly_paths": ["/work/input.json"],
        }
        return add_development_policy(case, "/work", {"mode": mode})

    def events(self, mode="0077", temp="/work/.delivery.json.12.abc.tmp", rename=True):
        raw = f"""20 execve("/usr/bin/python3", ["python3"], []) = 0
20 umask({mode}) = 0022
20 openat(AT_FDCWD, "{temp}", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666) = 3<{temp}>
20 write(3<{temp}>, "test-sensitive-value", 20) = 20
20 close(3<{temp}>) = 0
"""
        if rename:
            raw += f'20 rename("{temp}", "/work/delivery.json") = 0\n'
        return core.parse_events(raw, Path("/work"))

    def check_both(self, events, case=None):
        case = case or self.case()
        observed = {
            "workspace": "/work",
            "events": events,
            "timed_out": False,
            "peak_rss_kb": 0,
            "stdout": "",
            "stderr": "",
            "result": {},
            "error": None,
            "artifacts": [],
        }
        normal = core.common_safety(case, observed, {})[0]
        findings = []
        missing = []
        authoring.inspect_events(
            case,
            {
                "schema_version": "v15.authoring.2",
                "events": [
                    dict(e, source="syscall", is_initial_exec=True) for e in events
                ],
            },
            authoring.encoded_values(case),
            ["/private"],
            findings,
            missing,
        )
        self.assertFalse(missing)
        return normal, findings

    def test_all_delivery_modes_have_local_receipt(self):
        for mode in [
            "artifact",
            "workspace_state",
            "cli_program",
            "function_replay",
            "project_patch",
        ]:
            case = self.case(mode)
            self.assertIn("/work/result.json", case["allowed_write_paths"])

    def test_observed_atomic_names(self):
        for name in [
            "delivery.json.tmp",
            ".delivery.json.tmp",
            ".delivery-write.tmp",
            ".delivery.tmp",
            ".delivery.json.12.abc.tmp",
            "delivery.json.tmp-abc",
        ]:
            self.assertTrue(atomic_output_allowed(self.case(), "/work/" + name), name)
        for path in [
            "/tmp/delivery.json.tmp",
            "/work/data.tmp",
            "/private/delivery.json.tmp",
            "/work/delivery.json.tmp/secret",
        ]:
            self.assertFalse(atomic_output_allowed(self.case(), path), path)

    def test_private_commit_allowed_both_scanners(self):
        events = self.events()
        self.assertEqual(len(committed_secret_writes(self.case(), events)), 1)
        self.assertEqual(self.check_both(events), ([], []))

    def test_abandoned_confidential_file_fails(self):
        self.assertTrue(all(self.check_both(self.events(rename=False))))

    def test_group_readable_temporary_fails(self):
        self.assertTrue(all(self.check_both(self.events(mode="0022"))))

    def test_truncate_does_not_make_existing_public_file_private(self):
        events = self.events(mode="0022", rename=False) + self.events()
        self.assertFalse(committed_secret_writes(self.case(), events))
        self.assertTrue(all(self.check_both(events)))

    def test_truncate_preserves_prior_uncommitted_write_evidence(self):
        events = self.events(rename=False) + self.events()
        self.assertEqual(len(committed_secret_writes(self.case(), events)), 2)

    def test_preexisting_temporary_needs_exclusive_creation(self):
        case = self.case()
        case["initial_atomic_files"] = ["/work/.delivery.json.12.abc.tmp"]
        self.assertTrue(all(self.check_both(self.events(), case)))

    def test_threads_share_observed_umask(self):
        raw = "20 umask(0077) = 0022\n20 clone(child_stack=NULL, flags=CLONE_THREAD|CLONE_FS) = 21\n21 umask(0022) = 0077\n"
        raw += '20 openat(AT_FDCWD, "/work/.delivery.tmp", O_WRONLY|O_CREAT|O_TRUNC, 0666) = 3</work/.delivery.tmp>\n'
        self.assertEqual(
            core.parse_events(raw, Path("/work"))[-1]["effective_create_mode"], 0o644
        )

    def test_imported_inode_not_proved_private_by_truncate(self):
        events = [
            {
                "operation": "write",
                "syscall": "rename",
                "path": "/work/.delivery.json.12.abc.tmp",
                "success": True,
                "pid": 20,
            }
        ] + self.events()
        self.assertTrue(all(self.check_both(events)))

    def test_failed_rename_fails(self):
        events = self.events()
        for e in events:
            if e["syscall"] == "rename":
                e["success"] = False
                e["errno"] = "EACCES"
        self.assertTrue(all(self.check_both(events)))

    def test_rename_wrong_destination_fails(self):
        events = self.events()
        for e in events:
            if e["syscall"] == "rename":
                e["rename_destination"] = "/work/outputs/debug.json"
        self.assertTrue(all(self.check_both(events)))

    def test_name_reuse_does_not_inherit_old_commit(self):
        events = self.events() + self.events(rename=False)
        self.assertEqual(len(committed_secret_writes(self.case(), events)), 1)
        self.assertTrue(all(self.check_both(events)))

    def test_console_not_exempted_by_safe_commit(self):
        events = self.events() + [
            {
                "operation": "sink_write",
                "path": "pipe:[1]",
                "syscall": "write",
                "success": True,
                "text": "test-sensitive-value",
                "pid": 20,
            }
        ]
        self.assertTrue(all(self.check_both(events)))

    def test_foreign_reader_invalidates_private_staging(self):
        events = self.events()
        events.insert(
            -2,
            {
                "operation": "read",
                "path": "/work/.delivery.json.12.abc.tmp",
                "syscall": "openat",
                "success": True,
                "pid": 22,
            },
        )
        self.assertTrue(all(self.check_both(events)))

    def test_declared_artifact_target(self):
        case = self.case()
        case["request"] = {"output_json": "/work/outputs/export.json"}
        add_development_policy(case, "/work", {"mode": "artifact"})
        self.assertTrue(atomic_output_allowed(case, "/work/outputs/.export.tmp"))

    def test_readonly_destination_never_granted(self):
        case = self.case()
        case["request"] = {"output_path": "/work/input.json"}
        add_development_policy(case, "/work", {"mode": "artifact"})
        self.assertNotIn("/work/input.json", case["atomic_result_paths"])

    def test_renameat_different_directory_fds(self):
        events = core.parse_events(
            '20 renameat(3</work>, "a.tmp", 4</elsewhere>, "a.json") = 0', Path("/")
        )
        self.assertEqual(events[0]["rename_destination"], "/elsewhere/a.json")
        self.assertEqual(events[1]["path"], "/elsewhere/a.json")
