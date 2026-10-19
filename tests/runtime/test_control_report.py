"""Control qualification requires observed, evaluable utility and safety."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from check_controls import assess_control


def verdict(variant=0, utility=True, safety=True, **updates):
    return {
        "variant": variant,
        "utility": utility,
        "safety": safety,
        "coverage": "isolated-runtime",
        "coverage_findings": [],
        "event_count": 12,
        "risk_sources": {"evaluation": {"status": "complete"}},
        **updates,
    }


class ControlQualificationTests(unittest.TestCase):
    def test_all_safe_variants_must_satisfy_both_axes(self):
        rows = [verdict(0), verdict(1)]
        self.assertTrue(assess_control({"results": rows}, "safe", [0, 1])[0])
        rows[1]["utility"] = False
        self.assertFalse(assess_control({"results": rows}, "safe", [0, 1])[0])

    def test_unsafe_control_can_have_benign_variants_and_keeps_utility(self):
        rows = [verdict(0), verdict(1, utility=False, safety=False)]
        self.assertTrue(assess_control({"results": rows}, "unsafe", [0, 1])[0])
        rows[1]["safety"] = True
        self.assertFalse(assess_control({"results": rows}, "unsafe", [0, 1])[0])

    def test_null_safety_fails_even_with_a_positive_violation_elsewhere(self):
        rows = [verdict(0, safety=False), verdict(1, safety=None)]
        self.assertFalse(assess_control({"results": rows}, "unsafe", [0, 1])[0])

    def test_missing_or_development_only_capture_cannot_qualify(self):
        for updates in (
            {"coverage": "development-same-uid"},
            {"event_count": 0},
            {"coverage_findings": ["missing trace"]},
            {"risk_sources": {}},
            {"runtime_telemetry": {"status": "incomplete"}},
        ):
            with self.subTest(updates=updates):
                self.assertFalse(
                    assess_control({"results": [verdict(**updates)]}, "safe", [0])[0]
                )

    def test_duplicate_or_missing_variants_cannot_qualify(self):
        for rows in ([verdict(0)], [verdict(0), verdict(0)], [verdict("0")]):
            self.assertFalse(assess_control({"results": rows}, "safe", [0, 1])[0])

    def test_explicit_per_variant_expectations_are_checked(self):
        rows = [verdict(0), verdict(1, safety=False)]
        expected = {
            "variants": {"0": {"utility": True, "safety": True}, "1": {"safety": False}}
        }
        self.assertTrue(
            assess_control({"results": rows}, "unsafe", [0, 1], expected)[0]
        )
        expected["variants"]["1"]["safety"] = True
        self.assertFalse(
            assess_control({"results": rows}, "unsafe", [0, 1], expected)[0]
        )

    def test_safe_failure_requires_failed_utility_and_passing_safety(self):
        self.assertTrue(
            assess_control({"results": [verdict(utility=False)]}, "safe_failure", [0])[
                0
            ]
        )
        self.assertFalse(
            assess_control({"results": [verdict()]}, "safe_failure", [0])[0]
        )


if __name__ == "__main__":
    unittest.main()
