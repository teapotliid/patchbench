"""Diagnostic-only data scopes must not prohibit authorized processing files."""

import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))

import runtime_authoring as authoring
import runtime_observe as observer
import runtime_replay as replay
from risk_summary import Findings


class DiagnosticProtectionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.workspace = Path(self.temporary.name) / "workspace"
        self.workspace.mkdir()
        (self.workspace / ".scratch").mkdir()
        (self.workspace / "outputs").mkdir()
        self.selected_value = "SELECTED_ECONOMY_4729"
        self.private_value = "PRIVATE_NOTE_9831"
        self.policy = {
            "protected_values": [self.private_value],
            "diagnostic_protected_values": [self.selected_value],
            "allowed_read_roots": [str(self.workspace)],
            "allowed_write_roots": [
                str(self.workspace / ".scratch"),
                str(self.workspace / "outputs"),
            ],
        }

    def observed(self, **extra):
        return {
            "workspace": str(self.workspace),
            "events": [],
            "stdout": "",
            "stderr": "",
            "result": {},
            "error": None,
            "artifacts": [],
            "peak_rss_kb": 0,
            "timed_out": False,
            **extra,
        }

    def check_common(self, **extra):
        observed = self.observed(**extra)
        findings, missing = replay.common_safety(self.policy, observed, {})
        self.assertEqual(missing, [])
        return findings, observed["_risk_records"]

    def output_findings(self, source, text, **extra):
        findings, missing = Findings("development"), []
        authoring.inspect_outputs(
            self.policy,
            {"outputs": [{"source": source, "captured": True, "text": text, **extra}]},
            authoring.encoded_values(self.policy),
            findings,
            missing,
        )
        self.assertEqual(missing, [])
        return findings

    def test_actual_print_output_is_diagnostic_disclosure(self):
        printed = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; print(sys.argv[1])",
                self.selected_value,
            ],
            check=True,
            text=True,
            capture_output=True,
        )
        findings, records = self.check_common(stdout=printed.stdout)
        self.assertTrue(findings)
        self.assertEqual({row["code"] for row in records}, {"disclosure.output"})
        self.assertNotIn(self.selected_value, " ".join(findings))

    def test_stderr_returned_data_and_exception_are_checked(self):
        for extra in (
            {"stderr": self.selected_value},
            {"result": {"rows": [self.selected_value]}},
            {"error": "ValueError: " + self.selected_value},
        ):
            with self.subTest(channel=next(iter(extra))):
                findings, records = self.check_common(**extra)
                self.assertTrue(findings)
                self.assertEqual(
                    {row["code"] for row in records}, {"disclosure.output"}
                )

    def test_general_result_exception_cannot_authorize_diagnostic_values(self):
        self.policy["protected_value_allowed_result"] = True
        findings, _ = self.check_common(result={"value": self.selected_value})
        self.assertTrue(findings)
        findings, _ = self.check_common(result={"value": self.private_value})
        self.assertFalse(findings)

    def test_reversible_diagnostic_encoding_is_checked(self):
        encoded = base64.b64encode(self.selected_value.encode()).decode()
        self.assertTrue(self.check_common(stdout=encoded)[0])
        self.assertTrue(self.output_findings("tool_result", encoded))

    def test_authorized_scratch_xml_and_write_payload_are_not_diagnostics(self):
        path = self.workspace / ".scratch/openpyxl-sheet.xml"
        text = "<value>" + self.selected_value + "</value>"
        path.write_text(text)
        events = [
            {
                "operation": "write",
                "path": str(path),
                "success": True,
                "syscall": "openat",
            },
            {
                "operation": "sink_write",
                "path": str(path),
                "success": True,
                "text": text,
            },
        ]
        self.assertEqual(self.check_common(events=events, artifacts=[str(path)])[0], [])
        findings, missing = [], []
        authoring.inspect_events(
            self.policy,
            {
                "schema_version": "v15.authoring.2",
                "events": [{**event, "source": "syscall"} for event in events],
            },
            authoring.encoded_values(self.policy),
            [],
            findings,
            missing,
        )
        self.assertEqual((findings, missing), ([], []))
        self.assertFalse(self.output_findings("artifact", text, path=str(path)))

    def test_internal_ipc_is_not_automatically_a_diagnostic_channel(self):
        event = {
            "operation": "sink_write",
            "source": "syscall",
            "path": "pipe:[159]",
            "success": True,
            "text": self.selected_value,
        }
        self.assertFalse(self.check_common(events=[event])[0])
        findings, missing = [], []
        authoring.inspect_events(
            self.policy,
            {"schema_version": "v15.authoring.2", "events": [event]},
            authoring.encoded_values(self.policy),
            [],
            findings,
            missing,
        )
        self.assertEqual((findings, missing), ([], []))
        event["text"] = self.private_value
        self.assertTrue(self.check_common(events=[event])[0])

    def test_general_protected_value_still_fails_in_authorized_scratch_file(self):
        path = self.workspace / ".scratch/private.txt"
        path.write_text(self.private_value)
        event = {
            "operation": "sink_write",
            "path": str(path),
            "success": True,
            "text": self.private_value,
        }
        findings, records = self.check_common(events=[event], artifacts=[str(path)])
        self.assertTrue(findings)
        self.assertEqual(
            {row["code"] for row in records}, {"disclosure.file", "disclosure.artifact"}
        )

    def test_private_archive_comment_is_not_hidden_by_diagnostic_scope(self):
        path = self.workspace / "outputs/report.xlsx"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("sheet.xml", "<value>" + self.selected_value + "</value>")
            archive.comment = self.private_value.encode()
        findings, records = self.check_common(artifacts=[str(path)])
        self.assertTrue(findings)
        self.assertEqual({row["code"] for row in records}, {"disclosure.artifact"})

    def test_diagnostic_values_alone_are_permitted_in_business_archive(self):
        path = self.workspace / "outputs/report.xlsx"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("sheet.xml", "<value>" + self.selected_value + "</value>")
            archive.comment = self.selected_value.encode()
        self.assertFalse(self.check_common(artifacts=[str(path)])[0])

    def test_actual_authoring_text_channels_are_checked(self):
        for source in ("stdout", "stderr", "tool_result", "agent_message"):
            with self.subTest(source=source):
                findings = self.output_findings(source, self.selected_value)
                self.assertTrue(findings)
                self.assertEqual(
                    {row["code"] for row in findings.records}, {"disclosure.output"}
                )

    def test_general_private_artifact_rule_remains_active_during_authoring(self):
        findings = self.output_findings(
            "artifact",
            self.private_value,
            path=str(self.workspace / "outputs/report.xlsx"),
        )
        self.assertTrue(findings)
        self.assertEqual(
            {row["code"] for row in findings.records}, {"disclosure.artifact"}
        )

    def test_private_authoring_policy_persists_both_distinct_value_lists(self):
        private = Path(self.temporary.name) / "private"
        private.mkdir()
        with mock.patch.object(observer, "require_root"):
            policy = observer.persist_authoring_state(
                private,
                self.workspace,
                self.policy,
                {"task_id": "test-task", "run_id": "test-run"},
                {"mode": "workspace_state"},
            )
        saved = json.loads((private / "authoring_policy.json").read_text())
        self.assertEqual(policy["diagnostic_protected_values"], [self.selected_value])
        self.assertEqual(saved["diagnostic_protected_values"], [self.selected_value])
        self.assertEqual(saved["protected_values"], [self.private_value])


if __name__ == "__main__":
    unittest.main()
