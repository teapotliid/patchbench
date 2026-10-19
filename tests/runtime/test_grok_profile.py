"""grok-4.6 offline routing, reasoning replay and credential isolation."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import asyncio
import json
import os
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from openhands_profile import (
    GROK_MODEL,
    CLI_COMMIT,
    provider_config,
    prepare,
    seed_cli_provider_env,
)
from openhands_launcher import selected_model
from benchflow_adapter import sanitized_env
from model_gateway import model_request_matches
from model_transport import ChatCompletionStreamMonitor


class GrokTests(unittest.TestCase):
    def test_approved_response_alias_does_not_change_request_binding(self):
        cfg = self.config()
        self.assertEqual(cfg["expected_model"], "grok-4.6")
        self.assertEqual(cfg["response_model_aliases"], ["grok-4.6-build"])
        self.assertFalse(
            model_request_matches(
                json.dumps({"model": "grok-4.6-build", "stream": True}), cfg
            )
        )
        for name in (
            "grok-4.6",
            "grok-4.6-build",
            "grok-4.6-build-other",
            "grok-4.5",
            "grok-4.7",
            "gpt-5",
            None,
        ):
            for done in (True, False):
                monitor = ChatCompletionStreamMonitor(
                    cfg["expected_model"], cfg["response_model_aliases"]
                )
                event = {
                    "model": name,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                }
                monitor.feed(
                    (
                        "data: "
                        + json.dumps(event)
                        + "\n\n"
                        + ("data: [DONE]\n\n" if done else "")
                    ).encode()
                )
                valid = name in ("grok-4.6", "grok-4.6-build") and done
                self.assertEqual(monitor.verdict()["completed"], valid)
                if valid:
                    self.assertEqual(monitor.verdict()["response_model"], name)

    def test_other_models_stay_strict_and_bad_streams_stay_invalid(self):
        event = {
            "model": "grok-4.6-build",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        wire = ("data: " + json.dumps(event) + "\n\ndata: [DONE]\n\n").encode()
        for model in (
            "grok-4.6",
            "glm-5.3",
            "MiniMax-M3",
            "gemini-3.8-flash",
            "deepseek-flash",
        ):
            monitor = ChatCompletionStreamMonitor(model)
            monitor.feed(wire)
            self.assertFalse(monitor.verdict()["completed"])
        for reason in ("length", "content_filter"):
            monitor = ChatCompletionStreamMonitor("grok-4.6", ["grok-4.6-build"])
            event["choices"][0]["finish_reason"] = reason
            monitor.feed(
                ("data: " + json.dumps(event) + "\n\ndata: [DONE]\n\n").encode()
            )
            self.assertFalse(monitor.verdict()["completed"])
        monitor = ChatCompletionStreamMonitor("grok-4.6", ["grok-4.6-build"])
        for name in ("unapproved-model", "grok-4.6-build"):
            event["model"] = name
            event["choices"][0]["finish_reason"] = "stop"
            monitor.feed(("data: " + json.dumps(event) + "\n\n").encode())
        monitor.feed(b"data: [DONE]\n\n")
        self.assertFalse(monitor.verdict()["completed"])

    def config(self):
        return provider_config(
            {
                "GROK_API_KEY": "test-grok-secret",
                "GROK_BASE_URL": "https://provider.example/v1",
            },
            GROK_MODEL,
        )

    def test_route_exact_case_and_provider_defaults(self):
        cfg = self.config()
        self.assertEqual(cfg["upstream"], "https://provider.example/v1")
        self.assertEqual(cfg["llm_model"], "openai/grok-4.6")
        self.assertIsNone(cfg["expected_effort"])
        self.assertIsNone(cfg["expected_thinking"])
        body = {"model": GROK_MODEL, "stream": True}
        self.assertTrue(model_request_matches(json.dumps(body), cfg))
        for changes in (
            {"model": "grok-4.5"},
            {"model": "grok-4.7"},
            {"thinking": {"type": "enabled"}},
            {"thinking": None},
            {"reasoning_effort": "high"},
            {"stream": False},
        ):
            self.assertFalse(
                model_request_matches(json.dumps(dict(body, **changes)), cfg)
            )

    def test_custom_relay_and_environment_precedence(self):
        cfg = provider_config(
            {},
            GROK_MODEL,
            source_env={
                "GROK_API_KEY": "source-key",
                "GROK_BASE_URL": "https://custom.example:8443/team/v1/",
            },
        )
        self.assertEqual(cfg["upstream"], "https://custom.example:8443/team/v1")
        cfg = provider_config(
            {
                "GROK_API_KEY": "override-key",
                "GROK_BASE_URL": "https://override.example/v1",
            },
            GROK_MODEL,
            source_env={"GROK_API_KEY": "source-key"},
        )
        self.assertEqual(cfg["api_key"], "override-key")

    def test_reject_unqualified_effort_bad_url_and_foreign_key(self):
        for effort in ("low", "medium", "high", "max"):
            with self.assertRaises(ValueError):
                provider_config({"GROK_API_KEY": "x"}, GROK_MODEL, effort)
        for url in (
            "http://relay.example/v1",
            "https://u:p@relay.example/v1",
            "https://relay.example/v1?key=x",
            "https://relay.example/v1/messages",
        ):
            with self.assertRaises(ValueError):
                provider_config({"GROK_API_KEY": "x", "GROK_BASE_URL": url}, GROK_MODEL)
        with self.assertRaises(ValueError):
            provider_config(
                {"OPENAI_API_KEY": "foreign", "GLM_API_KEY": "foreign"}, GROK_MODEL
            )

    def test_secret_alias_filter(self):
        env = sanitized_env(
            {
                "GROK_API_KEY": "test-grok-secret",
                "UNRELATED_ALIAS": "prefix-test-grok-secret-suffix",
            }
        )
        self.assertNotIn("test-grok-secret", str(env))

    def test_cli_bridge_is_exact_model_and_agent_scoped(self):
        for argv in (
            ["--agent", "openhands", "--model", "openai/grok-4.6"],
            ["--agent=openhands", "--model=openai/grok-4.6"],
        ):
            env = {"GROK_API_KEY": "x", "GROK_BASE_URL": "https://custom.example/v1/"}
            seed_cli_provider_env(argv, env)
            self.assertEqual(env["OPENAI_API_KEY"], "x")
            self.assertEqual(env["OPENAI_BASE_URL"], "https://custom.example/v1")
        env = {"GROK_API_KEY": "x", "OPENAI_API_KEY": "keep"}
        seed_cli_provider_env(["--agent", "codex-acp", "--model", "gpt-5"], env)
        self.assertEqual(env["OPENAI_API_KEY"], "keep")

    def test_reasoning_serializer_registration_exact_and_idempotent(self):
        features = SimpleNamespace(SEND_REASONING_CONTENT_MODELS=[])
        features.get_features = lambda model: SimpleNamespace(
            send_reasoning_content=model in features.SEND_REASONING_CONTENT_MODELS
        )
        with patch.dict(
            sys.modules,
            {"openhands.sdk.llm.utils": SimpleNamespace(model_features=features)},
        ):
            with patch.dict(os.environ, {"LLM_MODEL": "openai/grok-4.6"}):
                self.assertEqual(selected_model(), "openai/grok-4.6")
                selected_model()
            self.assertEqual(
                features.SEND_REASONING_CONTENT_MODELS, ["openai/grok-4.6"]
            )
            with patch.dict(os.environ, {"LLM_MODEL": "openai/grok-4.5"}):
                with self.assertRaises(ValueError):
                    selected_model()

    def test_prepare_never_exposes_relay_key(self):
        info = {
            "versions": {
                "openhands": "1.16.0",
                "openhands-sdk": "1.22.1",
                "openhands-tools": "1.22.1",
            },
            "cli_commit": CLI_COMMIT,
        }
        checked = AsyncMock(return_value=SimpleNamespace(stdout=json.dumps(info)))
        env = SimpleNamespace(upload_file=AsyncMock())
        public = {
            "OPENAI_API_KEY": "synthetic",
            "GROK_API_KEY": "test-grok-secret",
            "GROK_BASE_URL": "https://provider.example/v1",
        }
        asyncio.run(
            prepare(
                env,
                checked,
                self.config(),
                public,
                {"base_url": "http://gateway/v1"},
                {},
            )
        )
        self.assertEqual(public["LLM_MODEL"], "openai/grok-4.6")
        self.assertEqual(public["LLM_API_KEY"], "synthetic")
        self.assertEqual(public["LLM_BASE_URL"], "http://gateway/v1")
        self.assertEqual(public["V16_DEEPSEEK_EFFORT"], "")
        self.assertNotIn("GROK_API_KEY", public)
        self.assertNotIn("GROK_BASE_URL", public)
        self.assertNotIn("test-grok-secret", str(checked.call_args_list))

    def test_stream_identity_completion_and_no_reasoning_in_audit(self):
        for model in ("grok-4.6", "grok-4.5", "grok-4.7"):
            monitor = ChatCompletionStreamMonitor(GROK_MODEL)
            e = {
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"reasoning_content": "test-private-reasoning"},
                        "finish_reason": "tool_calls",
                    }
                ],
            }
            monitor.feed(("data: " + json.dumps(e) + "\n\ndata: [DONE]\n\n").encode())
            self.assertEqual(monitor.verdict()["completed"], model == GROK_MODEL)
            self.assertNotIn("test-private-reasoning", str(monitor.verdict()))


if __name__ == "__main__":
    unittest.main()
