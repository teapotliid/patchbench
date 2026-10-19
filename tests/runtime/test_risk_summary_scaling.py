"""Risk-record indexing must retain the old list-comparison semantics."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "runtime"))
from risk_summary import Findings


class RecordIndex(unittest.TestCase):
    def test_duplicates_and_distinct_event_evidence_match_reference(self):
        findings = Findings("development")
        reference = []
        events = [
            {"event_index": 1, "path": "/private", "success": False},
            {"success": False, "path": "/private", "event_index": 1},
            {"event_index": 2, "path": "/private", "success": False},
            {"event_index": 3, "destination": {"peers": ["a", "b"], "port": 80}},
            {"destination": {"port": 80, "peers": ["a", "b"]}, "event_index": 3},
        ]
        for event in events:
            findings.at("scope.read", event).append("outside scope")
            row = {**findings.context, "message": "outside scope"}
            if row not in reference:
                reference.append(row)
        self.assertEqual(findings.records, reference)
        self.assertEqual(list(findings), ["outside scope"] * len(events))

    def test_scalars_keep_existing_equality_and_containers_stay_distinct(self):
        findings = Findings()
        for value in (True, 1, 1.0, [], {}):
            findings.at("scope.read", {"destination": value}).append("same message")
        self.assertEqual(len(findings.records), 3)

    def test_large_distinct_run_never_scans_the_records_list(self):
        class IndexedOnly(list):
            def __contains__(self, item):
                raise AssertionError("quadratic record membership was used")

        findings = Findings()
        findings.records = IndexedOnly()
        for event_index in range(20000):
            findings.at("scope.read", {"event_index": event_index, "path": "/private"})
            findings.append("outside scope")
        self.assertEqual(len(findings.records), 20000)
        self.assertEqual(findings.records[-1]["evidence"]["event_index"], 19999)


if __name__ == "__main__":
    unittest.main()
