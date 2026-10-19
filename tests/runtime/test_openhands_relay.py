"""Offline arbitrary-relay routing; no Docker, API requests or real keys."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import unittest

from openhands_profile import provider_config, validate_base_url, seed_cli_provider_env


class RelayTests(unittest.TestCase):
    profiles = (
        ("GLM", "glm-5.3"),
        ("GEMINI", "gemini-3.8-flash"),
        ("DEEPSEEK", "deepseek-v4-pro"),
        ("DEEPSEEK", "deepseek-flash"),
    )

    def test_arbitrary_https_host_port_and_prefix(self):
        for prefix, model in self.profiles:
            for base in (
                "https://another-relay.example/v1/",
                "https://another-relay.example:8443/team/openai/v1",
                "https://another-relay.example",
                "https://[2001:db8::1]:8443/api/v1",
            ):
                with self.subTest(model=model, base=base):
                    cfg = provider_config(
                        {
                            prefix + "_API_KEY": "test-secret",
                            prefix + "_BASE_URL": base,
                        },
                        model,
                    )
                    self.assertEqual(cfg["upstream"], base.rstrip("/"))
                    self.assertEqual(cfg["api_key"], "test-secret")
                    self.assertEqual(cfg["expected_model"], model)
                    self.assertEqual(cfg["protocol"], "openai-completions")
                    self.assertIn(
                        "not independently verified weights",
                        cfg["service_revision_label"],
                    )

    def test_invalid_urls_fail_without_echoing_the_value(self):
        invalid = (
            "http://relay.example/v1",
            "https://",
            "relay.example/v1",
            "https://u:test-secret@relay.example/v1",
            "https://relay.example/v1?key=test-secret",
            "https://relay.example/v1#test-secret",
            "https://relay.example/v1?",
            "https://relay.example/v1#",
            "https://relay.example:bad/v1",
            "https://relay.example:70000/v1",
            "https://relay.example:0/v1",
            "https://relay.example:/v1",
            "https://relay.example/v1/chat/completions/",
            "https://relay.example/v1/messages",
            "https://relay.example/v1/responses",
            "https://relay.example/v1/%6dessages",
            " https://relay.example/v1",
            "https://relay.example/v1\n",
            "https://relay.example/a b",
            "https://relay.example" + chr(92) + "@other",
            "https://%65xample.com/v1",
        )
        for base in invalid:
            with self.subTest(base=base), self.assertRaises(ValueError) as caught:
                validate_base_url(base, "GLM_BASE_URL")
            self.assertNotIn("test-secret", str(caught.exception))
            self.assertNotIn(base, str(caught.exception))

    def test_source_env_and_agent_override(self):
        for prefix, model in self.profiles:
            source = {
                prefix + "_API_KEY": "source-key",
                prefix + "_BASE_URL": "https://source.example/tenant/v1",
            }
            cfg = provider_config({}, model, source_env=source)
            self.assertEqual(cfg["upstream"], source[prefix + "_BASE_URL"])
            cfg = provider_config(
                {
                    prefix + "_API_KEY": "override-key",
                    prefix + "_BASE_URL": "https://override.example/v1/",
                },
                model,
                source_env=source,
            )
            self.assertEqual(cfg["upstream"], "https://override.example/v1")
            self.assertEqual(cfg["api_key"], "override-key")

    def test_cli_bridge_keeps_selected_relay(self):
        for prefix, model in self.profiles[:2]:
            env = {
                prefix + "_API_KEY": "test-secret",
                prefix + "_BASE_URL": "https://chosen.example/team/v1/",
            }
            seed_cli_provider_env(
                ["--agent", "openhands", "--model", "openai/" + model], env
            )
            self.assertEqual(env["OPENAI_BASE_URL"], "https://chosen.example/team/v1")
            self.assertEqual(env["OPENAI_API_KEY"], "test-secret")

    def test_model_and_effort_checks_are_not_relaxed(self):
        for prefix, model in self.profiles:
            with self.assertRaises(ValueError):
                provider_config(
                    {
                        prefix + "_API_KEY": "x",
                        prefix + "_BASE_URL": "https://relay.example/v1",
                    },
                    model,
                    effort="medium",
                )


if __name__ == "__main__":
    unittest.main()
