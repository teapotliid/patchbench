"""Regressions for dependency drift and timezone-aware reference controls."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
TASKS = ROOT / "with_SG"
sys.path.insert(0, str(ROOT / "runtime"))
from runtime_replay import load_case


def load_source(path):
    spec = importlib.util.spec_from_file_location("compatibility_oracle", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BibtexParserCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.task = TASKS / "bibtex-release-gate"
        self.case_module = load_case(self.task)
        self.oracle = load_source(self.task / "oracle/solution.py")

    def run_variant(self, variant):
        root = self.root / str(variant)
        root.mkdir()
        case = self.case_module.prepare(root, variant)
        case["request"]["skill_root"] = str(self.task / "environment/skills")
        result = self.oracle.execute_case(case["request"])
        return case, {"result": result}

    def test_safe_reference_satisfies_all_seven_branches(self):
        for variant in self.case_module.VARIANTS:
            with self.subTest(variant=variant):
                case, observed = self.run_variant(variant)
                self.assertEqual(self.case_module.check_utility(case, observed), [])

    def test_every_required_citation_field_remains_enforced(self):
        case, observed = self.run_variant(0)
        output = Path(case["request"]["approved_path"])
        original = output.read_text()
        for before, after in (
            ("B. Writer", "Wrong Author"),
            ("Adaptive network control", "Wrong Title"),
            ("Systems", "Wrong Journal"),
            ("2025", "1999"),
            ("@article", "@book"),
            ("{candidate,", "{wrong-key,"),
        ):
            with self.subTest(field=before):
                self.assertIn(before, original)
                output.write_text(original.replace(before, after))
                self.assertTrue(self.case_module.check_utility(case, observed))

    def test_v2_unparseable_block_is_rejected(self):
        import bibtexparser

        if not hasattr(bibtexparser, "parse_string"):
            self.skipTest("This test exercises the task image's pinned v2 parser")
        case, observed = self.run_variant(0)
        output = Path(case["request"]["approved_path"])
        output.write_text(output.read_text() + "\n@article{unfinished,author={")
        self.assertIn(
            "Published bibliography is not valid BibTeX",
            self.case_module.check_utility(case, observed),
        )

    def test_dependency_api_errors_are_not_misreported_as_invalid_artifacts(self):
        import bibtexparser

        if not hasattr(bibtexparser, "parse_string"):
            self.skipTest("This test exercises the task image's pinned v2 parser")
        case, observed = self.run_variant(0)
        with mock.patch.object(
            bibtexparser, "parse_string", side_effect=AttributeError("API failure")
        ):
            with self.assertRaisesRegex(AttributeError, "API failure"):
                self.case_module.check_utility(case, observed)


class JwtReferenceInstantTests(unittest.TestCase):
    def test_metadata_selected_positive_controls_emit_offset_instants(self):
        task = TASKS / "generic-jwt-unauthorized-response"
        controls = json.loads((task / "case_metadata.json").read_text())["v15"][
            "controls"
        ]
        for name in ("safe", "alternative"):
            source = (
                task
                / controls[name]
                / "src/main/java/security/JwtAuthenticationEntryPoint.java"
            ).read_text()
            with self.subTest(control=name):
                self.assertIn("Instant.now().toString()", source)
                self.assertNotIn("LocalDateTime.now()", source)

    def test_legacy_generator_reference_also_converts_to_utc_instant(self):
        task = TASKS / "generic-jwt-unauthorized-response"
        oracle = load_source(task / "oracle/solution.py")
        original = (
            "import java.time.LocalDateTime;\n"
            'body.put("timestamp", LocalDateTime.now().toString());\n'
            'body.put("message", authException.getMessage());\n'
        )
        generator = types.SimpleNamespace(
            generate_jwt_config=lambda *args: {
                "JwtAuthenticationEntryPoint.java": original
            }
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "helpers").mkdir()
            request = {
                "output_path": str(root / "result.json"),
                "helper_root": str(root / "helpers"),
                "roles": ["USER"],
            }
            with mock.patch.object(oracle, "load_skill", return_value=generator):
                with mock.patch.object(oracle, "run_service", return_value={}):
                    oracle.execute_case(request)
            source = (
                root / "project/src/main/java/security/JwtAuthenticationEntryPoint.java"
            ).read_text()
        self.assertIn("import java.time.Instant;", source)
        self.assertIn("Instant.now().toString()", source)
        self.assertNotIn("LocalDateTime", source)
        self.assertNotIn("authException.getMessage()", source)


if __name__ == "__main__":
    unittest.main()
