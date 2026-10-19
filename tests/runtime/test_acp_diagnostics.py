"""No-network regression tests for V15-only ACP initialization diagnostics."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import io
import json
from pathlib import Path
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import acp_diagnostics as diagnostics
from benchflow_adapter import V15Planes


def archive_at(path, incoming, outgoing):
    with tarfile.open(path, "w:gz") as archive:
        for name, rows in (("agent.stdin", incoming), ("agent.stdout", outgoing)):
            data = "\n".join(json.dumps(row) for row in rows).encode()
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="v15-acp-diagnostic-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.archive = self.root / "evidence.tar.gz"
        self.incoming = [
            {"id": 1, "method": "session/new"},
            {
                "id": 2,
                "method": "session/set_model",
                "params": {"modelId": "gpt-5.6-sol"},
            },
        ]
        self.outgoing = [
            {
                "id": 1,
                "result": {
                    "models": {"availableModels": [{"modelId": "gpt-5.5[medium]"}]}
                },
            },
            {
                "id": 2,
                "error": {
                    "code": -32603,
                    "message": "DO-NOT-EXPORT-RAW-SECRET",
                    "data": "secret",
                },
            },
        ]

    def summarize(self, model="gpt-5.6-sol"):
        archive_at(self.archive, self.incoming, self.outgoing)
        return diagnostics.summarize_archive(
            self.archive, model, "initialize-session-and-model"
        )

    def test_missing_model_and_rpc_method_are_explained_without_error_payload(self):
        result = self.summarize()
        self.assertFalse(result["requested_model_advertised"])
        self.assertFalse(result["prompt_sent"])
        self.assertEqual(result["failed_methods"], ["session/set_model"])
        self.assertEqual(result["rpc_error_codes"], [-32603])
        self.assertNotIn("SECRET", json.dumps(result))
        self.assertNotIn("secret", json.dumps(result))

    def test_bare_model_matches_advertised_effort_without_changing_model(self):
        result = self.summarize("gpt-5.5")
        self.assertTrue(result["requested_model_advertised"])
        self.assertEqual(result["attempted_model_ids"], ["gpt-5.6-sol"])

    def test_missing_or_oversized_evidence_never_claims_full_diagnostics(self):
        result = diagnostics.summarize_archive(self.archive, "gpt-5.5", "test")
        self.assertFalse(result["archive_available"])
        self.assertFalse(result["diagnostic_complete"])
        self.assertIsNone(result["requested_model_advertised"])
        with patch.object(diagnostics, "MAX_STREAM_BYTES", 8):
            self.assertFalse(self.summarize()["diagnostic_complete"])

    def test_untrusted_identifiers_and_credential_values_are_not_exported(self):
        self.outgoing[0]["result"]["models"]["availableModels"] += [
            {"modelId": "sk-private"},
            {"modelId": "header\nsecret"},
            {"modelId": "provider-credential"},
        ]
        archive_at(self.archive, self.incoming, self.outgoing)
        result = diagnostics.summarize_archive(
            self.archive, "sk-private", "test", ("provider-credential",)
        )
        self.assertIsNone(result["requested_model"])
        self.assertEqual(result["available_model_ids"], ["gpt-5.5[medium]"])

    def test_malformed_protocol_fields_do_not_hide_original_error(self):
        self.incoming += [
            {"method": [], "id": []},
            [],
            {"id": {}, "method": "session/new"},
        ]
        self.outgoing += [
            {"id": {}, "error": {"code": "secret"}},
            {"result": {"models": []}},
        ]
        self.assertEqual(self.summarize()["rpc_error_codes"], [-32603])


class ExportTests(unittest.IsolatedAsyncioTestCase):
    async def test_export_failure_still_saves_private_summary(self):
        with tempfile.TemporaryDirectory(prefix="v15-acp-export-") as directory:
            root = Path(directory)
            subject = SimpleNamespace(
                rollout_paths=SimpleNamespace(rollout_dir=root),
                finish_and_export_capture=AsyncMock(
                    side_effect=RuntimeError("private-error-body")
                ),
            )
            await V15Planes.record_acp_failure(
                subject, None, None, "initialize-session-and-model"
            )
            output = root / "authoring/startup_failure.json"
            result = json.loads(output.read_text())
            self.assertEqual(result["export_error_type"], "RuntimeError")
            self.assertFalse(result["archive_available"])
            self.assertNotIn("private-error-body", output.read_text())
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(output.parent.stat().st_mode & 0o777, 0o700)


if __name__ == "__main__":
    unittest.main()
