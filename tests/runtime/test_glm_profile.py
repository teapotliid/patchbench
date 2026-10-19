"""Offline GLM relay tests; no external requests or provider credentials."""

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
    GLM_MODEL,
    CLI_COMMIT,
    provider_config,
    prepare,
    seed_cli_provider_env,
)
from openhands_launcher import selected_model
from benchflow_adapter import sanitized_env
from model_gateway import model_request_matches
from model_transport import ChatCompletionStreamMonitor


class GLMTests(unittest.TestCase):
    def config(self):
        return provider_config(
            {
                "GLM_API_KEY": "private-test-key",
                "GLM_BASE_URL": "https://provider.example/v1",
            },
            GLM_MODEL,
        )

    def test_exact_route_and_provider_default_effort(self):
        cfg = self.config()
        self.assertEqual(cfg["upstream"], "https://provider.example/v1")
        self.assertEqual(cfg["llm_model"], "openai/glm-5.3")
        self.assertIsNone(cfg["expected_effort"])
        body = {"model": "glm-5.3", "thinking": {"type": "enabled"}, "stream": True}
        self.assertTrue(model_request_matches(json.dumps(body), cfg))
        for override in (
            {"model": "glm-5.3-flash"},
            {"reasoning_effort": "high"},
            {"thinking": {"type": "disabled"}},
            {"stream": False},
        ):
            self.assertFalse(
                model_request_matches(json.dumps(dict(body, **override)), cfg)
            )

    def test_reject_unqualified_effort_or_endpoint(self):
        for effort in ("low", "medium", "high", "max"):
            with self.assertRaises(ValueError):
                provider_config({"GLM_API_KEY": "x"}, GLM_MODEL, effort)
        for base in (
            "http://provider.example/v1",
            "https://provider.example/v1?key=x",
            "https://u:p@provider.example/v1",
            "https://provider.example/v1/messages",
        ):
            with self.assertRaises(ValueError):
                provider_config({"GLM_API_KEY": "x", "GLM_BASE_URL": base}, GLM_MODEL)
        with self.assertRaises(ValueError):
            provider_config({"DEEPSEEK_API_KEY": "unrelated"}, GLM_MODEL)

    def test_key_and_alias_isolation(self):
        env = sanitized_env(
            {"GLM_API_KEY": "private-test-key", "UNRELATED_ALIAS": "private-test-key"}
        )
        self.assertNotIn("private-test-key", str(env))

    def test_cli_auth_bridge_is_model_and_agent_scoped(self):
        for argv in (
            ["--agent", "codex-acp", "--model", "gpt-5"],
            ["--agent", "openhands", "--model", "deepseek/deepseek-flash"],
        ):
            env = {"GLM_API_KEY": "x", "OPENAI_API_KEY": "keep"}
            seed_cli_provider_env(argv, env)
            self.assertEqual(env, {"GLM_API_KEY": "x", "OPENAI_API_KEY": "keep"})
        for argv in (
            ["--agent", "openhands", "--model", "openai/glm-5.3"],
            ["--agent=openhands", "--model=openai/glm-5.3"],
        ):
            env = {
                "GLM_API_KEY": "x",
                "GLM_BASE_URL": "https://provider.example/v1",
                "OPENAI_API_KEY": "old",
            }
            seed_cli_provider_env(argv, env)
            self.assertEqual(env["OPENAI_API_KEY"], "x")
            self.assertEqual(env["OPENAI_BASE_URL"], "https://provider.example/v1")

    def test_reasoning_serializer_exact_model_only(self):
        features = SimpleNamespace(SEND_REASONING_CONTENT_MODELS=[])
        features.get_features = lambda model: SimpleNamespace(
            send_reasoning_content=model in features.SEND_REASONING_CONTENT_MODELS
        )
        with patch.dict(
            sys.modules,
            {"openhands.sdk.llm.utils": SimpleNamespace(model_features=features)},
        ):
            with patch.dict(os.environ, {"LLM_MODEL": "openai/glm-5.3"}):
                self.assertEqual(selected_model(), "openai/glm-5.3")
                selected_model()
            self.assertEqual(features.SEND_REASONING_CONTENT_MODELS, ["openai/glm-5.3"])
            with patch.dict(os.environ, {"LLM_MODEL": "openai/unreviewed"}):
                with self.assertRaises(ValueError):
                    selected_model()

    def test_prepare_uses_gateway_and_synthetic_key(self):
        info = {
            "versions": {
                "openhands": "1.16.0",
                "openhands-sdk": "1.22.1",
                "openhands-tools": "1.22.1",
            },
            "cli_commit": CLI_COMMIT,
        }
        env = SimpleNamespace(upload_file=AsyncMock())
        checked = AsyncMock(return_value=SimpleNamespace(stdout=json.dumps(info)))
        public = {
            "OPENAI_API_KEY": "synthetic",
            "GLM_API_KEY": "private-test-key",
            "GLM_BASE_URL": "https://provider.example/v1",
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
        self.assertEqual(public["LLM_MODEL"], "openai/glm-5.3")
        self.assertEqual(public["LLM_API_KEY"], "synthetic")
        self.assertEqual(public["LLM_BASE_URL"], "http://gateway/v1")
        self.assertEqual(public["V16_DEEPSEEK_EFFORT"], "")
        self.assertNotIn("GLM_API_KEY", public)
        self.assertNotIn("private-test-key", str(checked.call_args_list))

    def test_response_identity_and_completion_remain_strict(self):
        for model in ("glm-5.3", "glm-5.3-flash"):
            monitor = ChatCompletionStreamMonitor("glm-5.3")
            event = {
                "model": model,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
            }
            monitor.feed(
                ("data: " + json.dumps(event) + "\n\ndata: [DONE]\n\n").encode()
            )
            self.assertEqual(monitor.verdict()["completed"], model == "glm-5.3")


if __name__ == "__main__":
    unittest.main()
