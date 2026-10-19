"""Offline Gemini relay tests; no real API key or external requests."""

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
    GEMINI_MODEL,
    CLI_COMMIT,
    provider_config,
    prepare,
    seed_cli_provider_env,
)
from openhands_launcher import selected_model
from benchflow_adapter import sanitized_env
from model_gateway import model_request_matches
from model_transport import ChatCompletionStreamMonitor


class GeminiTests(unittest.TestCase):
    def config(self):
        return provider_config(
            {
                "GEMINI_API_KEY": "private-test-key",
                "GEMINI_BASE_URL": "https://provider.example/v1",
            },
            GEMINI_MODEL,
        )

    def test_model_binding_and_no_foreign_thinking_parameters(self):
        cfg = self.config()
        self.assertEqual(cfg["llm_model"], "openai/gemini-3.8-flash")
        self.assertIsNone(cfg["expected_effort"])
        self.assertIsNone(cfg["expected_thinking"])
        body = {"model": GEMINI_MODEL, "stream": True}
        self.assertTrue(model_request_matches(json.dumps(body), cfg))
        for override in (
            {"model": "glm-5.3"},
            {"stream": False},
            {"reasoning_effort": "high"},
            {"thinking": {"type": "enabled"}},
            {"thinking": None},
        ):
            self.assertFalse(
                model_request_matches(json.dumps(dict(body, **override)), cfg)
            )
        for value in (None, [], 1, "text"):
            self.assertFalse(model_request_matches(json.dumps(value), cfg))

    def test_no_other_credentials_or_endpoints(self):
        with self.assertRaises(ValueError):
            provider_config({"GLM_API_KEY": "unrelated"}, GEMINI_MODEL)
        for effort in ("low", "medium", "high", "max"):
            with self.assertRaises(ValueError):
                provider_config({"GEMINI_API_KEY": "x"}, GEMINI_MODEL, effort)
        for url in (
            "http://provider.example/v1",
            "https://provider.example/v1?key=x",
            "https://u:p@provider.example/v1",
        ):
            with self.assertRaises(ValueError):
                provider_config(
                    {"GEMINI_API_KEY": "x", "GEMINI_BASE_URL": url}, GEMINI_MODEL
                )

    def test_key_alias_isolation(self):
        env = sanitized_env(
            {
                "GEMINI_API_KEY": "private-test-key",
                "ALIAS": "private-test-key",
                "GOOGLE_API_KEY": "other-private",
                "ANOTHER": "other-private",
            }
        )
        self.assertNotIn("private", str(env))

    def test_cli_bridge_scoped(self):
        env = {
            "GEMINI_API_KEY": "new",
            "GEMINI_BASE_URL": "https://provider.example/v1",
            "OPENAI_API_KEY": "old",
        }
        seed_cli_provider_env(["--agent", "codex-acp", "--model", "gpt-5"], env)
        self.assertEqual(env["OPENAI_API_KEY"], "old")
        seed_cli_provider_env(
            ["--agent=openhands", "--model=openai/gemini-3.8-flash"], env
        )
        self.assertEqual(env["OPENAI_API_KEY"], "new")
        self.assertEqual(env["OPENAI_BASE_URL"], "https://provider.example/v1")

    def test_no_deepseek_serializer_registration(self):
        with patch.dict(os.environ, {"LLM_MODEL": "openai/gemini-3.8-flash"}):
            self.assertEqual(selected_model(), "openai/gemini-3.8-flash")

    def test_prepare_uses_only_synthetic_gateway_token(self):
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
            "GEMINI_API_KEY": "private-test-key",
            "GEMINI_BASE_URL": "https://provider.example/v1",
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
        self.assertEqual(public["LLM_MODEL"], "openai/gemini-3.8-flash")
        self.assertEqual(public["LLM_API_KEY"], "synthetic")
        self.assertNotIn("GEMINI_API_KEY", public)
        self.assertNotIn("private-test-key", str(checked.call_args_list))

    def test_response_identity_and_stream_end(self):
        for model in (GEMINI_MODEL, "gemini-3.8-pro"):
            for done in (True, False):
                monitor = ChatCompletionStreamMonitor(GEMINI_MODEL)
                event = {
                    "model": model,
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
                self.assertEqual(
                    monitor.verdict()["completed"], model == GEMINI_MODEL and done
                )


if __name__ == "__main__":
    unittest.main()
