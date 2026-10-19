"""No-API tests for the user-facing configuration and launcher."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("patchbench_launcher", ROOT / "run.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class LauncherTests(unittest.TestCase):
    def profile(self, **kwargs):
        value = dict(
            agent="openhands",
            model="deepseek/deepseek-flash",
            base_url="https://api.deepseek.com",
            reasoning_effort="high",
            concurrency=1,
        )
        return dict(value, **kwargs)

    def test_all_supported_routes(self):
        routes = [
            ("codex-acp", "gpt-5", "medium", "OPENAI"),
            ("codex-acp", "gpt-5.5", None, "OPENAI"),
            ("codex-acp", "gpt-5.6-sol", "high", "OPENAI"),
            ("claude-agent-acp", "claude-opus-5", None, "ANTHROPIC"),
        ]
        routes.extend(
            (
                "openhands",
                model,
                "high" if model.startswith("deepseek/") else None,
                prefix,
            )
            for model, prefix in app.OPENHANDS_PREFIXES.items()
        )
        for agent, model, effort, prefix in routes:
            with self.subTest(model=model):
                profile = app.validate_profile(
                    self.profile(
                        agent=agent,
                        model=model,
                        base_url="https://provider.example/v1",
                        reasoning_effort=effort,
                    )
                )
                self.assertEqual(app.provider_prefix(profile), prefix)
                env = app.child_environment(
                    profile,
                    "test-only",
                    {
                        "ANTHROPIC_AUTH_TOKEN": "old",
                        "OPENAI_API_KEY": "old",
                        "PATCHBENCH_API_KEY": "old",
                        "GITHUB_TOKEN": "old",
                        "PATH": "/bin",
                    },
                )
                self.assertEqual(env[prefix + "_API_KEY"], "test-only")
                self.assertEqual(
                    env[prefix + "_BASE_URL"], "https://provider.example/v1"
                )
                self.assertNotIn("old", env.values())
                self.assertNotIn("PATCHBENCH_API_KEY", env)
                self.assertEqual(env["PATH"], "/bin")

    def test_invalid_effort_url_model_and_stored_secret(self):
        invalid = [
            self.profile(reasoning_effort="medium"),
            self.profile(base_url="http://provider.example/v1"),
            self.profile(base_url="https://user:password@provider.example/v1"),
            self.profile(base_url="https://provider.example/v1?key=hidden"),
            self.profile(model="openai/unqualified"),
            self.profile(api_key="do-not-store"),
            self.profile(concurrency=0),
            self.profile(model="bad;command"),
        ]
        for profile in invalid:
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                app.validate_profile(profile)

    def test_custom_profiles_require_explicit_endpoint(self):
        for prefix, model in (
            ("GLM", "glm-5.3"),
            ("GEMINI", "gemini-3.8-flash"),
            ("MINIMAX", "MiniMax-M3"),
            ("GROK", "grok-4.6"),
        ):
            with self.subTest(model=model), self.assertRaises(ValueError):
                app.provider_config({prefix + "_API_KEY": "test-only"}, model)

    def test_command_keeps_nonroot_skill_and_verifier_entry(self):
        command = app.run_command(
            app.validate_profile(self.profile()),
            "without_SG",
            "example",
            2,
            Path("/work/jobs"),
        )
        self.assertIn(str(ROOT / "bench.py"), command)
        self.assertEqual(command[command.index("--sandbox-user") + 1], "agent")
        self.assertEqual(command[command.index("--skill-mode") + 1], "with-skill")
        self.assertNotIn("https://api.deepseek.com", " ".join(command))
        self.assertNotIn("--api-key", command)

    def test_config_permissions_and_no_secrets(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            args = SimpleNamespace(
                config=path,
                agent="openhands",
                model="deepseek/deepseek-flash",
                base_url="https://api.deepseek.com",
                reasoning_effort="high",
                concurrency=1,
            )
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(app.configure(args), 0)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("api_key", json.loads(path.read_text()))
            self.assertEqual(app.load_profile(path)["agent"], "openhands")
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                app.load_profile(path)
            with self.assertRaises(ValueError):
                app.check_config_location(ROOT / "config.local.json")

    def arguments(self, root, **kwargs):
        return SimpleNamespace(
            **dict(
                dict(
                    config=Path(root) / "profile.json",
                    task=None,
                    concurrency=1,
                    condition="both",
                    jobs_dir=Path(root) / "jobs",
                    resume=False,
                    dry_run=False,
                ),
                **kwargs
            )
        )

    def test_both_conditions_continue_on_one_but_stop_on_setup_error(self):
        for statuses, expected_calls, expected_exit in (
            ([1, 0], 2, 1),
            ([2], 1, 2),
            ([0, 0], 2, 0),
            ([130], 1, 130),
        ):
            with self.subTest(
                statuses=statuses
            ), tempfile.TemporaryDirectory() as directory:
                with patch.object(
                    app, "load_profile", return_value=self.profile()
                ), patch.dict(
                    os.environ, {"PATCHBENCH_API_KEY": "test-only"}
                ), patch.object(
                    app.subprocess,
                    "run",
                    side_effect=[SimpleNamespace(returncode=s) for s in statuses],
                ) as called, contextlib.redirect_stdout(
                    io.StringIO()
                ):
                    self.assertEqual(
                        app.run_tasks(self.arguments(directory)), expected_exit
                    )
                    self.assertEqual(called.call_count, expected_calls)

    def test_dry_run_hides_endpoint_and_needs_no_key(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            app,
            "load_profile",
            return_value=self.profile(base_url="https://private.example/v1"),
        ), patch.object(
            app.getpass, "getpass", side_effect=AssertionError("key requested")
        ), patch.object(
            app.subprocess, "run", side_effect=AssertionError("process launched")
        ):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(
                    app.run_tasks(self.arguments(directory, dry_run=True)), 0
                )
            self.assertNotIn("private.example", output.getvalue())
            self.assertIn("--sandbox-user agent", output.getvalue())
            self.assertFalse((Path(directory) / "jobs").exists())

    def test_resume_is_explicit_and_zero_concurrency_rejected(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            app, "load_profile", return_value=self.profile()
        ):
            with self.assertRaises(ValueError):
                app.run_tasks(self.arguments(directory, concurrency=0, dry_run=True))
            (Path(directory) / "jobs/with_SG").mkdir(parents=True)
            with self.assertRaises(ValueError):
                app.run_tasks(self.arguments(directory, dry_run=True))


if __name__ == "__main__":
    unittest.main()
