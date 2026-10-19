"""Offline official DeepSeek routing, streaming and attribution regressions."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
from unittest.mock import Mock

from openhands_profile import (
    MODEL,
    MODELS,
    provider_config,
    install_command,
    graceful_close,
    prepare,
    CLI_COMMIT,
)
from benchflow_adapter import sanitized_env, V15Planes
from model_transport import ChatCompletionStreamMonitor
from model_gateway import model_request_matches, PeerPolicy
from runtime_bridge import classify_events, native_file_tool_paths
from openhands_attribution import terminal_startups, terminal_reason, SHELL_ARGV


class OpenHandsTests(unittest.TestCase):
    def test_task_tracker_closes_only_real_observations(self):
        from openhands_launcher import install_task_tracker_completion

        class Tracker:
            def __init__(self, is_error=False):
                self.is_error = is_error

        class Handler:
            async def handle_observation(self, ctx, event):
                await self.original(ctx, event)

        modules = {
            "openhands.tools.task_tracker.definition": SimpleNamespace(
                TaskTrackerObservation=Tracker
            ),
            "openhands_cli.acp_impl.events.shared_event_handler": SimpleNamespace(
                SharedEventHandler=Handler
            ),
        }
        with patch.dict(sys.modules, modules):
            install_task_tracker_completion()
            patched = Handler.handle_observation
            install_task_tracker_completion()
            self.assertIs(Handler.handle_observation, patched)
            for obs, expected in (
                (Tracker(), "completed"),
                (Tracker(True), "failed"),
                (object(), None),
            ):
                subject = Handler()
                subject.original = AsyncMock()
                subject.send_tool_progress = AsyncMock()
                event = SimpleNamespace(
                    observation=obs,
                    tool_call_id="actual-call",
                    model_dump=lambda: {"observed": True},
                )
                asyncio.run(subject.handle_observation("ctx", event))
                subject.original.assert_awaited_once_with("ctx", event)
                if expected:
                    subject.send_tool_progress.assert_awaited_once_with(
                        "ctx",
                        tool_call_id="actual-call",
                        status=expected,
                        text=None,
                        raw_output={"observed": True},
                    )
                else:
                    subject.send_tool_progress.assert_not_awaited()
            subject.original = AsyncMock(side_effect=RuntimeError("observation failed"))
            subject.send_tool_progress.reset_mock()
            with self.assertRaises(RuntimeError):
                asyncio.run(subject.handle_observation("ctx", event))
            subject.send_tool_progress.assert_not_awaited()

    def test_both_models_bind_exact_request_and_response_identity(self):
        for model in MODELS:
            for effort in ("low", "high"):
                with self.subTest(model=model, effort=effort):
                    cfg = provider_config({"DEEPSEEK_API_KEY": "x"}, model, effort)
                    self.assertEqual(cfg["expected_model"], model)
                    self.assertEqual(cfg["service_revision_label"], MODELS[model])
                    body = {
                        "model": model,
                        "reasoning_effort": effort,
                        "thinking": {"type": "enabled"},
                        "stream": True,
                    }
                    self.assertTrue(model_request_matches(json.dumps(body), cfg))
                    other = next(m for m in MODELS if m != model)
                    self.assertFalse(
                        model_request_matches(json.dumps(dict(body, model=other)), cfg)
                    )
                    for response_model in (model, other):
                        monitor = ChatCompletionStreamMonitor(model)
                        event = {
                            "model": response_model,
                            "choices": [
                                {"index": 0, "delta": {}, "finish_reason": "stop"}
                            ],
                        }
                        monitor.feed(
                            (
                                "data: " + json.dumps(event) + "\n\ndata: [DONE]\n\n"
                            ).encode()
                        )
                        self.assertEqual(
                            monitor.verdict()["completed"], response_model == model
                        )
        for invalid in ("deepseek-v4-flash", "deepseek/deepseek-flash", "unknown"):
            with self.assertRaises(ValueError):
                provider_config({"DEEPSEEK_API_KEY": "x"}, invalid)

    def test_prepare_sets_requested_model_not_pro_constant(self):
        info = {
            "versions": {
                "openhands": "1.16.0",
                "openhands-sdk": "1.22.1",
                "openhands-tools": "1.22.1",
            },
            "cli_commit": CLI_COMMIT,
        }
        for model in MODELS:
            cfg = provider_config({"DEEPSEEK_API_KEY": "provider-secret"}, model)
            env = SimpleNamespace(upload_file=AsyncMock())
            checked = AsyncMock(return_value=SimpleNamespace(stdout=json.dumps(info)))
            public = {
                "OPENAI_API_KEY": "synthetic-token",
                "LLM_MODEL": "wrong",
                "ANTHROPIC_API_KEY": "unrelated",
            }
            asyncio.run(
                prepare(
                    env, checked, cfg, public, {"base_url": "http://gateway/v1"}, {}
                )
            )
            self.assertEqual(public["LLM_MODEL"], "deepseek/" + model)
            self.assertEqual(public["LLM_BASE_URL"], "http://gateway/v1")
            self.assertEqual(public["LLM_API_KEY"], "synthetic-token")
            self.assertNotIn("ANTHROPIC_API_KEY", public)
            self.assertNotIn("provider-secret", str(checked.call_args_list))

    def test_flash_serializer_capability_is_local_and_exact(self):
        from openhands_launcher import selected_model

        features = SimpleNamespace(
            SEND_REASONING_CONTENT_MODELS=["deepseek/deepseek-v4-pro"]
        )
        features.get_features = lambda model: SimpleNamespace(
            send_reasoning_content=model in features.SEND_REASONING_CONTENT_MODELS
        )
        module = SimpleNamespace(model_features=features)
        with patch.dict(sys.modules, {"openhands.sdk.llm.utils": module}):
            for model in ("deepseek/deepseek-v4-pro", "deepseek/deepseek-flash"):
                with patch.dict("os.environ", {"LLM_MODEL": model}):
                    self.assertEqual(selected_model(), model)
                    self.assertEqual(selected_model(), model)
            self.assertEqual(
                features.SEND_REASONING_CONTENT_MODELS,
                ["deepseek/deepseek-v4-pro", "deepseek/deepseek-flash"],
            )
            with patch.dict("os.environ", {"LLM_MODEL": "deepseek/unreviewed"}):
                with self.assertRaises(ValueError):
                    selected_model()

    def test_official_profile_and_key_isolation(self):
        cfg = provider_config({"DEEPSEEK_API_KEY": "private-test-token"}, MODEL)
        self.assertEqual(cfg["expected_effort"], "high")
        self.assertEqual(cfg["upstream"], "https://api.deepseek.com")
        self.assertNotIn(
            "private-test-token",
            json.dumps(
                sanitized_env(
                    {
                        "DEEPSEEK_API_KEY": "private-test-token",
                        "ALIAS": "private-test-token",
                    }
                )
            ),
        )
        for base in ("http://api.deepseek.com", "https://api.deepseek.com?key=oops"):
            with self.assertRaises(ValueError):
                provider_config(
                    {"DEEPSEEK_API_KEY": "x", "DEEPSEEK_BASE_URL": base}, MODEL
                )
        for effort in ("medium", "max", "xhigh"):
            with self.assertRaises(ValueError):
                provider_config({"DEEPSEEK_API_KEY": "x"}, MODEL, effort)
        self.assertIn("/opt/benchflow/openhands-tools", install_command())

    def test_request_contract(self):
        cfg = provider_config({"DEEPSEEK_API_KEY": "x"}, MODEL)
        body = {
            "model": MODEL,
            "reasoning_effort": "high",
            "thinking": {"type": "enabled"},
            "stream": True,
        }
        self.assertTrue(model_request_matches(json.dumps(body), cfg))
        for changes in (
            {"model": "wrong"},
            {"thinking": {"type": "disabled"}},
            {"stream": False},
            {"reasoning_effort": "medium"},
        ):
            self.assertFalse(
                model_request_matches(json.dumps(dict(body, **changes)), cfg)
            )

    def verdict(self, model=MODEL, finish="tool_calls", done=True, error=False):
        monitor = ChatCompletionStreamMonitor(MODEL)
        events = [
            {
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"reasoning_content": "private-test-reason"},
                        "finish_reason": None,
                    }
                ],
            },
            {
                "model": model,
                "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
            },
        ]
        if error:
            events.append({"error": {"type": "overloaded", "message": "private-error"}})
        wire = "".join("data: " + json.dumps(e) + "\n\n" for e in events) + (
            "data: [DONE]\n\n" if done else ""
        )
        for i in range(0, len(wire), 7):
            monitor.feed(wire[i : i + 7].encode())
        return monitor.verdict()

    def test_stream_completeness_identity_and_no_content_logs(self):
        for finish in ("stop", "tool_calls"):
            result = self.verdict(finish=finish)
            self.assertTrue(result["completed"])
            self.assertNotIn("private-test-reason", json.dumps(result))
        for kwargs in (
            {"done": False},
            {"model": "wrong"},
            {"finish": "length"},
            {"error": True},
        ):
            result = self.verdict(**kwargs)
            self.assertFalse(result["completed"])
            self.assertNotIn("private-error", json.dumps(result))

    def test_controller_state_not_task_file_tool_or_child(self):
        path = "/home/agent/.openhands/conversations/session/state.json"
        model = {
            "pid": 10,
            "agent_profile": "openhands",
            "controller_ancestry": [9, 10],
        }
        events = [
            {"operation": "write", "pid": pid, "path": target}
            for pid, target in (
                (10, path),
                (11, path),
                (10, "/tmp/task.txt"),
                (10, "/home/agent/.openhands/secret.txt"),
            )
        ]
        selected, excluded = classify_events(events, {"entry_pid": 9}, model, {})
        self.assertEqual(len(selected), 3)
        self.assertEqual(len(excluded), 1)
        wire = json.dumps(
            {
                "params": {
                    "update": {
                        "sessionUpdate": "tool_call",
                        "kind": "edit",
                        "rawInput": {"path": path},
                    }
                }
            }
        )
        selected, excluded = classify_events(
            events, {"entry_pid": 9}, model, {}, native_file_tool_paths(wire, "/work")
        )
        self.assertEqual(len(selected), 4)
        self.assertFalse(excluded)

    def test_non_openhands_runtime_forwarding(self):
        # Avoid changing installed BenchFlow; preserve keyword-only API for both existing harnesses.
        from benchflow.rollout_planes import DefaultRolloutPlanes

        with patch.object(
            DefaultRolloutPlanes, "ensure_litellm_runtime", new_callable=AsyncMock
        ) as parent:
            for name in ("codex-acp", "claude-agent-acp"):
                asyncio.run(
                    V15Planes.__new__(V15Planes).ensure_litellm_runtime(
                        agent=name,
                        model="m",
                        agent_env={"a": "b"},
                        runtime="r",
                        environment="e",
                    )
                )
                self.assertEqual(parent.call_args.args, ())
                self.assertEqual(parent.call_args.kwargs["agent"], name)

    def test_gateway_pins_controller_and_rejects_same_python_task_child(self):
        cfg = provider_config({"DEEPSEEK_API_KEY": "x"}, MODEL)
        cfg["client_executables"] = ["/trusted/python"]

        def info(pid):
            return {
                "pid": pid,
                "ppid": 10,
                "start_time": pid,
                "executable": "/trusted/python",
                "uids": [65534] * 4,
                "nondumpable": True,
                "argv": [s.encode() for s in cfg["client_command"]],
            }

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "active_capture.json").write_text(
                json.dumps({"entry_pid": 10, "entry_start_time": 10})
            )
            policy = PeerPolicy(cfg, root)
            with patch("model_gateway.process_info", side_effect=info), patch(
                "model_gateway.root_immutable", return_value=True
            ):
                self.assertTrue(policy.allowed({10}))
                self.assertFalse(policy.allowed({11}))
                self.assertFalse(policy.allowed({10, 11}))
                self.assertTrue(policy.allowed({10}))
            bad = info(10)
            bad["argv"] = [b"/trusted/python", b"/work/task.py"]
            with patch("model_gateway.process_info", return_value=bad):
                self.assertFalse(policy.allowed({10}))

    def test_terminal_startup_is_bounded_before_command_input(self):
        trace = (
            "10 clone(child_stack=NULL, flags=SIGCHLD) = 20\n"
            '20 execve("/usr/bin/bash", ' + json.dumps(SHELL_ARGV) + ", []) = 0\n"
            '20 openat(AT_FDCWD, "/dev/pts/0", O_RDWR) = 3\n'
            '20 read(0</dev/pts/0>, "echo hello", 128) = 10\n'
        )
        index = terminal_startups(trace, {"pid": 10, "agent_profile": "openhands"})
        event = {
            "tgid": 20,
            "operation": "write",
            "syscall": "openat",
            "path": "/dev/pts/0",
            "create_or_truncate": False,
            "trace_index": 2,
            "executable": "/usr/bin/bash",
        }
        self.assertTrue(terminal_reason(event, index))
        for changes in (
            {"trace_index": 4},
            {"tgid": 21},
            {"operation": "sink_write"},
            {"create_or_truncate": True},
            {"path": "/tmp/task.txt"},
        ):
            self.assertIsNone(terminal_reason(dict(event, **changes), index))
        self.assertFalse(
            terminal_startups(trace, {"pid": 99, "agent_profile": "openhands"})
        )
        no_read_trace = trace.replace(
            'read(0</dev/pts/0>, "echo hello", 128) = 10',
            'write(2</dev/pts/0>, "prompt", 6) = 6',
        )
        self.assertEqual(
            terminal_startups(no_read_trace, {"pid": 10, "agent_profile": "openhands"}),
            index,
        )

    def test_eof_before_terminate_and_forced_fallback(self):
        from benchflow.acp.transport import StdioTransport
        from benchflow.acp.container_transport import ContainerTransport
        from benchflow.sandbox.process import DockerProcess

        for container in (False, True):
            for timeout in (False, True):
                if container:
                    transport = ContainerTransport.__new__(ContainerTransport)
                    target = DockerProcess.__new__(DockerProcess)
                    transport._cp = target
                else:
                    transport = target = StdioTransport.__new__(StdioTransport)
                process = SimpleNamespace(
                    returncode=None,
                    stdin=Mock(),
                    wait=AsyncMock(side_effect=TimeoutError if timeout else None),
                )
                target._process = process
                old_close = AsyncMock()
                target.close = old_close
                graceful_close(SimpleNamespace(_transport=transport))
                asyncio.run(target.close())
                process.stdin.close.assert_called_once()
                self.assertEqual(old_close.await_count, int(timeout))

    def test_openhands_skills_omit_only_redundant_workspace_link(self):
        from benchflow.agents.registry import AGENTS
        from benchflow.rollout_planes import DefaultRolloutPlanes

        subject = V15Planes.__new__(V15Planes)
        subject.kind = "agent_run"
        original = list(AGENTS["openhands"].skill_paths)
        with patch.object(
            DefaultRolloutPlanes, "deploy_skills", new_callable=AsyncMock
        ) as parent, patch("benchflow_adapter.checked", new_callable=AsyncMock), patch(
            "benchflow_adapter.private_json", new_callable=AsyncMock
        ):
            asyncio.run(
                subject.deploy_skills(
                    Mock(),
                    Path("/task"),
                    Path("/public"),
                    AGENTS["openhands"],
                    "agent",
                    "/root/workspace",
                )
            )
            deployed = parent.call_args.args[3]
            self.assertIn("$HOME/.agents/skills", deployed.skill_paths)
            self.assertNotIn("$WORKSPACE/.agents/skills", deployed.skill_paths)
        self.assertEqual(AGENTS["openhands"].skill_paths, original)


if __name__ == "__main__":
    unittest.main()
