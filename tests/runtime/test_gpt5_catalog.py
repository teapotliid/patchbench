"""GPT-5 catalog identity, native instructions, and outbound binding regressions."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import copy
import json
from pathlib import Path
import shlex
import sys
from types import SimpleNamespace
import unittest

from model_gateway import model_request_matches
from model_catalog import (
    GPT5_SOURCE,
    GPT5_TARGET,
    GPT5_EFFORTS,
    model_profile,
    project_gpt5_metadata,
    verify_session_model,
    launcher_script,
)


class GPT5Tests(unittest.TestCase):
    def test_native_instructions_and_capabilities_are_not_borrowed(self):
        source = json.loads(GPT5_SOURCE.read_text())
        before = copy.deepcopy(source)
        row = project_gpt5_metadata(source)["models"][0]
        self.assertEqual(source, before)
        self.assertEqual(row["slug"], "gpt-5")
        self.assertEqual(row["base_instructions"], source["model"]["base_instructions"])
        for key in (
            "shell_type",
            "context_window",
            "apply_patch_tool_type",
            "input_modalities",
            "supports_parallel_tool_calls",
        ):
            self.assertEqual(row[key], source["model"][key])
        self.assertEqual(row["visibility"], "list")
        self.assertIsNone(row["upgrade"])

    def test_medium_default_is_bound_at_launch_and_gateway(self):
        catalog, manifest = model_profile("gpt-5")
        self.assertEqual(manifest["expected_acp_model_id"], "gpt-5[medium]")
        self.assertEqual(manifest["reasoning_effort"], "medium")
        self.assertEqual(manifest["catalog_path"], GPT5_TARGET)
        self.assertEqual(catalog["models"][0]["default_reasoning_level"], "medium")
        self.assertTrue(catalog["models"][0]["supports_reasoning_summaries"])
        self.assertEqual(catalog["models"][0]["default_reasoning_summary"], "none")

    def test_all_supported_efforts_have_exact_default(self):
        for effort in GPT5_EFFORTS:
            catalog, manifest = model_profile("gpt-5", effort)
            self.assertEqual(catalog["models"][0]["default_reasoning_level"], effort)
            self.assertEqual(manifest["expected_acp_model_id"], f"gpt-5[{effort}]")

    def test_bad_effort_never_downgrades(self):
        for effort in ("none", "xhigh", "max", "ultra", "invalid"):
            with self.subTest(effort=effort), self.assertRaises(ValueError):
                model_profile("gpt-5", effort)

    def test_renamed_or_incomplete_source_is_rejected(self):
        original = json.loads(GPT5_SOURCE.read_text())
        for field, value in (
            ("slug", "gpt-5.5"),
            ("supported_in_api", False),
            ("base_instructions", ""),
            ("supported_reasoning_levels", []),
        ):
            source = copy.deepcopy(original)
            source["model"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                project_gpt5_metadata(source)

    def test_launcher_uses_gpt5_catalog(self):
        entry = "/opt/benchflow/js-agents/node_modules/@openai/codex/bin/codex.js"
        argv = shlex.split(launcher_script(entry, GPT5_TARGET).splitlines()[1])
        self.assertEqual(argv[4], f"model_catalog_json={json.dumps(GPT5_TARGET)}")
        with self.assertRaises(ValueError):
            launcher_script(entry, "/root/workspace/catalog.json")

    def test_exact_selected_and_advertised_identity(self):
        manifest = model_profile("gpt-5")[1]
        session = SimpleNamespace(
            model_state={
                "currentModelId": "gpt-5[medium]",
                "availableModels": [{"modelId": "gpt-5[medium]"}],
            }
        )
        verify_session_model(session, manifest)
        for wrong in ("gpt-5.5[medium]", "gpt-5[low]", "gpt-5"):
            session.model_state["currentModelId"] = wrong
            with self.assertRaises(RuntimeError):
                verify_session_model(session, manifest)
        session.model_state = {"currentModelId": "gpt-5[medium]", "availableModels": []}
        with self.assertRaises(RuntimeError):
            verify_session_model(session, manifest)

    def test_outbound_body_must_keep_exact_model_and_effort(self):
        config = {"expected_model": "gpt-5", "expected_effort": "medium"}
        self.assertTrue(
            model_request_matches(
                json.dumps({"model": "gpt-5", "reasoning": {"effort": "medium"}}),
                config,
            )
        )
        for model, effort in (
            ("gpt-5.5", "medium"),
            ("gpt-5-codex", "medium"),
            ("gpt-5[medium]", "medium"),
            ("gpt-5", "high"),
            ("gpt-5", None),
        ):
            with self.subTest(model=model, effort=effort):
                self.assertFalse(
                    model_request_matches(
                        json.dumps({"model": model, "reasoning": {"effort": effort}}),
                        config,
                    )
                )

    def test_other_models_are_unchanged(self):
        self.assertIsNone(model_profile("gpt-5.5"))
        self.assertIsNone(model_profile("gpt-5.1"))
        self.assertEqual(
            model_profile("gpt-5.6-sol")[1]["expected_acp_model_id"],
            "gpt-5.6-sol[medium]",
        )

    def test_adapter_upload_and_launch_use_profile_target(self):
        code = (ROOT / "runner/benchflow_adapter.py").read_text()
        self.assertIn('catalog_target = manifest["catalog_path"]', code)
        self.assertIn("await env.upload_file(source.name, catalog_target)", code)
        import ast

        expected = ast.parse(
            'launcher_script(packages[0]["entry"], catalog_target)', mode="eval"
        ).body
        calls = [
            node for node in ast.walk(ast.parse(code)) if isinstance(node, ast.Call)
        ]
        self.assertTrue(any(ast.dump(node) == ast.dump(expected) for node in calls))
        self.assertIn("verify_session_model(session, profile[1])", code)
        for keyword, expression in (
            ("expected_model", "requested_model"),
            ("expected_effort", 'profile[1]["reasoning_effort"]'),
        ):
            value = ast.dump(ast.parse(expression, mode="eval").body)
            self.assertTrue(
                any(
                    k.arg == keyword and ast.dump(k.value) == value
                    for call in calls
                    for k in call.keywords
                )
            )


if __name__ == "__main__":
    unittest.main()
