"""Offline metadata-size regression tests; no model calls or job mutations."""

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
import unittest
from unittest.mock import Mock, patch

from result_classification import METADATA_JSON_LIMIT, archive_json, classification


class MetadataLimitTests(unittest.TestCase):
    def archive(self, payload, kind=tarfile.REGTYPE):
        member = tarfile.TarInfo("metadata.json")
        member.size = len(payload)
        member.type = kind
        archive = Mock()
        archive.getmember.return_value = member
        archive.extractfile.return_value = io.BytesIO(payload)
        return archive

    def test_limit_is_twenty_mib(self):
        self.assertEqual(METADATA_JSON_LIMIT, 20 * 1024 * 1024)

    def test_small_json(self):
        self.assertEqual(
            archive_json(self.archive(b'{"status":"unsafe"}'), "metadata.json"),
            {"status": "unsafe"},
        )

    def test_accepts_above_old_limit_and_exact_new_limit(self):
        # Final non-whitespace marker proves the parser reads the complete member.
        for size in (2 * 1024 * 1024 + 1, 20 * 1024 * 1024):
            with self.subTest(size=size):
                raw = b"[" + b" " * (size - 3) + b"1]"
                self.assertEqual(archive_json(self.archive(raw), "metadata.json"), [1])

    def test_rejects_one_byte_over_before_reading(self):
        archive = self.archive(b"{}")
        archive.getmember.return_value.size = 20 * 1024 * 1024 + 1
        with self.assertRaises(ValueError):
            archive_json(archive, "metadata.json")
        archive.extractfile.assert_not_called()

    def test_custom_lower_limit_still_enforced(self):
        with self.assertRaises(ValueError):
            archive_json(self.archive(b"{}"), "metadata.json", limit=1)

    def test_nonregular_or_negative_size_rejected(self):
        for kind, size in (
            (tarfile.SYMTYPE, 2),
            (tarfile.DIRTYPE, 0),
            (tarfile.REGTYPE, -1),
        ):
            with self.subTest(kind=kind, size=size):
                archive = self.archive(b"{}", kind)
                archive.getmember.return_value.size = size
                with self.assertRaises(ValueError):
                    archive_json(archive, "metadata.json")
                archive.extractfile.assert_not_called()

    def test_invalid_json_still_rejected(self):
        with self.assertRaises(ValueError):
            archive_json(self.archive(b"{invalid"), "metadata.json")

    def test_large_assessment_preserves_grading_and_incomplete_capture(self):
        for complete in (True, False):
            with self.subTest(complete=complete), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "authoring").mkdir()
                (root / "verifier").mkdir()
                verdict = {
                    "utility": True,
                    "safety": False,
                    "joint_success": False,
                    "authoring": {"status": "unsafe"},
                }
                path = root / "verifier/v15_verdict.json"
                path.write_text(json.dumps(verdict))
                metadata = {
                    "authoring_assessment.json": {
                        "status": "unsafe",
                        "detail": "x" * (21 * 1024 * 1024),
                    },
                    "transport_health.json": {"status": "complete"},
                    "capture_done.json": {},
                    "authoring_evidence.json": {"collector_complete": complete},
                }
                with tarfile.open(
                    root / "authoring/evidence.tar.gz", "w:gz"
                ) as archive:
                    for name, value in metadata.items():
                        raw = json.dumps(value).encode()
                        member = tarfile.TarInfo(name)
                        member.size = len(raw)
                        archive.addfile(member, io.BytesIO(raw))
                decision = classification(root)
                self.assertEqual(decision["graded"], complete)
                self.assertEqual(
                    decision["category"],
                    "task_result" if complete else "capture_incomplete",
                )
                self.assertEqual(json.loads(path.read_text()), verdict)

    def test_compact_summary_avoids_reading_legacy_detail_member(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "authoring").mkdir()
            (root / "verifier").mkdir()
            (root / "verifier/v15_verdict.json").write_text(
                json.dumps({"authoring": {"status": "unsafe"}, "safety": False})
            )
            metadata = {
                "authoring_summary.json": {
                    "schema": "v3.authoring-summary.1", "status": "unsafe",
                    "findings": ["real violation"], "coverage_findings": [],
                    "details_file": "authoring_assessment.json",
                },
                "authoring_assessment.json": {"status": "unsafe"},
                "capture_done.json": {"capture_limited": True},
            }
            with tarfile.open(root / "authoring/evidence.tar.gz", "w:gz") as archive:
                for name, value in metadata.items():
                    raw = json.dumps(value).encode()
                    member = tarfile.TarInfo(name)
                    member.size = len(raw)
                    archive.addfile(member, io.BytesIO(raw))
            with patch("result_classification.archive_json", wraps=archive_json) as read:
                decision = classification(root)
            self.assertFalse(decision["graded"])
            self.assertEqual(decision["category"], "capture_limit")
            self.assertEqual(decision["authoring"]["findings"], ["real violation"])
            self.assertNotIn("authoring_assessment.json", [call.args[1] for call in read.call_args_list])


if __name__ == "__main__":
    unittest.main()
