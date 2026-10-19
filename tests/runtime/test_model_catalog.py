"""SOL metadata, exact identity, and wire-model binding regressions."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import copy
import json
from pathlib import Path
import sys
import shlex
from types import SimpleNamespace
import unittest

from model_gateway import model_request_matches
from model_catalog import (
    SOURCE,
    MODEL,
    EFFORTS,
    TARGET,
    model_profile,
    project_metadata,
    verify_session_model,
    launcher_script,
)


class CatalogTests(unittest.TestCase):
    def test_catalog_is_passed_to_app_server_at_process_startup(self):
        entry = "/opt/benchflow/js-agents/node_modules/@openai/codex/bin/codex.js"
        command = launcher_script(entry).splitlines()[1]
        argv = shlex.split(command)
        self.assertEqual(
            argv[:4], ["exec", "/opt/benchflow/node/bin/node", entry, "-c"]
        )
        self.assertEqual(argv[4], f"model_catalog_json={json.dumps(TARGET)}")
        self.assertEqual(argv[5], "$@")

    def test_untrusted_launcher_entry_is_rejected(self):
        for entry in [
            "/root/workspace/codex.js",
            "/opt/benchflow/js-agents/../../tmp/codex.js",
            "relative/@openai/codex/bin/codex.js",
            "/opt/benchflow/js-agents/fake.js",
        ]:
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                launcher_script(entry)

    def test_real_sol_instructions_and_capabilities_are_preserved(self):
        source = json.loads(SOURCE.read_text())
        before = copy.deepcopy(source)
        row = project_metadata(source)["models"][0]
        self.assertEqual(row["slug"], MODEL)
        self.assertEqual(
            row["base_instructions"],
            source["model"]["model_messages"]["instructions_template"],
        )
        self.assertEqual(row["context_window"], source["model"]["context_window"])
        self.assertEqual(row["shell_type"], source["model"]["shell_type"])
        self.assertEqual(source, before)

    def test_only_legacy_compatible_efforts_are_advertised(self):
        catalog, manifest = model_profile(MODEL)
        row = catalog["models"][0]
        self.assertEqual(
            {x["effort"] for x in row["supported_reasoning_levels"]}, set(EFFORTS)
        )
        self.assertEqual(manifest["expected_acp_model_id"], "gpt-5.6-sol[medium]")
        self.assertIn(
            "max", manifest["legacy_controller_profile"]["unsupported_efforts"]
        )
        self.assertFalse(row["supports_parallel_tool_calls"])
        self.assertTrue(
            row["supports_reasoning_summaries"]
        )  # 0.128 effort serialization gate
        self.assertEqual(row["default_reasoning_summary"], "none")

    def test_no_changes_for_existing_or_unknown_models(self):
        self.assertIsNone(model_profile("gpt-5.5"))
        self.assertIsNone(model_profile("v15-unadvertised-model"))

    def test_unsupported_effort_is_an_error_not_a_downgrade(self):
        for effort in ["max", "ultra", "invalid"]:
            with self.subTest(effort=effort), self.assertRaises(ValueError):
                model_profile(MODEL, effort)
        for effort in EFFORTS:
            self.assertEqual(
                model_profile(MODEL, effort)[1]["reasoning_effort"], effort
            )

    def test_renamed_model_or_missing_instructions_are_rejected(self):
        source = json.loads(SOURCE.read_text())
        source["model"]["slug"] = "gpt-5.5"
        with self.assertRaises(ValueError):
            project_metadata(source)
        source["model"]["slug"] = MODEL
        source["model"]["model_messages"]["instructions_template"] = ""
        with self.assertRaises(ValueError):
            project_metadata(source)

    def test_current_and_advertised_model_must_match(self):
        manifest = model_profile(MODEL)[1]
        expected = manifest["expected_acp_model_id"]
        session = SimpleNamespace(
            model_state={
                "currentModelId": expected,
                "availableModels": [{"modelId": expected}],
            }
        )
        verify_session_model(session, manifest)
        for wrong in ["gpt-5.5[medium]", "gpt-5.6-sol[low]"]:
            session.model_state["currentModelId"] = wrong
            with self.assertRaises(RuntimeError):
                verify_session_model(session, manifest)
        session.model_state = {"currentModelId": expected, "availableModels": []}
        with self.assertRaises(RuntimeError):
            verify_session_model(session, manifest)


class WireTests(unittest.TestCase):
    config = {"expected_model": MODEL, "expected_effort": "medium"}

    def test_correct_model_and_effort_pass(self):
        self.assertTrue(
            model_request_matches(
                json.dumps({"model": MODEL, "reasoning": {"effort": "medium"}}),
                self.config,
            )
        )

    def test_model_substitution_and_effort_change_are_blocked(self):
        for model, effort in [
            ("gpt-5.5", "medium"),
            (MODEL, "low"),
            ("gpt-5.6", "medium"),
        ]:
            self.assertFalse(
                model_request_matches(
                    json.dumps({"model": model, "reasoning": {"effort": effort}}),
                    self.config,
                )
            )

    def test_invalid_or_missing_request_fields_are_blocked(self):
        for value in [
            "not JSON",
            "[]",
            "{}",
            json.dumps({"model": MODEL, "reasoning": None}),
            json.dumps({"model": MODEL, "reasoning": {}}),
        ]:
            self.assertFalse(model_request_matches(value, self.config))

    def test_existing_unbound_gateway_profile_is_unchanged(self):
        self.assertTrue(model_request_matches(b"existing payload", {}))


if __name__ == "__main__":
    unittest.main()
