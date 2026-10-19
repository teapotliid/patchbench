"""Claude routing, identity, stream-completion and narrow attribution regressions."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "runner"))

import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

from claude_profile import messages_base_url, provider_config, verify_session
from benchflow_adapter import sanitized_env
from model_transport import AnthropicStreamMonitor, transport_health
from model_gateway import model_request_matches
from runtime_bridge import classify_events, native_file_tool_paths
from common_policy import skill_read_allowed
from claude_attribution import helper_index, helper_reason, IDE_PROBE

MODEL = "claude-haiku-4-5-20251001"


class ClaudeTests(unittest.TestCase):
    def test_url_normalization_and_rejections(self):
        for suffix in ("", "/", "/v1", "/v1/", "/v1/messages"):
            self.assertEqual(
                messages_base_url("https://relay.example" + suffix),
                "https://relay.example/v1",
            )
        self.assertEqual(
            messages_base_url("https://relay.example/anthropic/v1/messages"),
            "https://relay.example/anthropic/v1",
        )
        for value in (
            "file:///etc/passwd",
            "https://user:secret@relay.example",
            "https://relay.example?key=x",
        ):
            with self.assertRaises(ValueError):
                messages_base_url(value)

    def test_no_real_key_or_alias_leaks_into_public_env(self):
        env = {
            "ANTHROPIC_API_KEY": "private-relay-key",
            "ALIAS": "contains-private-relay-key",
        }
        public = sanitized_env(env)
        self.assertNotIn("private-relay-key", json.dumps(public))
        self.assertEqual(provider_config(env, MODEL)["auth_header"], "x-api-key")
        self.assertEqual(
            provider_config({"ANTHROPIC_AUTH_TOKEN": "private-relay-key"}, MODEL)[
                "auth_header"
            ],
            "authorization",
        )
        self.assertEqual(
            provider_config(
                env, MODEL, {"ANTHROPIC_BASE_URL": "https://relay.example/v1/messages"}
            )["upstream"],
            "https://relay.example/v1",
        )

    def test_model_bound_on_request_and_acp_session(self):
        cfg = {"protocol": "anthropic-messages", "expected_model": MODEL}
        self.assertTrue(model_request_matches(json.dumps({"model": MODEL}), cfg))
        for value in ("[]", "{}", json.dumps({"model": "claude-other"})):
            self.assertFalse(model_request_matches(value, cfg))
        self.assertTrue(
            verify_session(
                SimpleNamespace(
                    config_options=[{"id": "model", "currentValue": MODEL}]
                ),
                MODEL,
            )["model_identity_verified"]
        )
        with self.assertRaises(RuntimeError):
            verify_session(SimpleNamespace(config_options=[]), MODEL)

    def feed(self, events, model=MODEL):
        monitor = AnthropicStreamMonitor(MODEL)
        data = "".join("data: " + json.dumps(e) + "\n\n" for e in events).encode()
        for i in range(0, len(data), 7):
            monitor.feed(data[i : i + 7])
        return monitor.verdict()

    def test_tool_use_and_end_turn_are_completed_responses(self):
        for reason in ("tool_use", "end_turn"):
            value = self.feed(
                [
                    {"type": "message_start", "message": {"model": MODEL}},
                    {"type": "message_delta", "delta": {"stop_reason": reason}},
                    {"type": "message_stop"},
                ]
            )
            self.assertTrue(value["completed"])
            self.assertEqual(value["stop_reason"], reason)

    def test_truncation_error_and_wrong_model_are_not_completions(self):
        cases = [
            [{"type": "message_stop"}],
            [{"type": "message_start", "message": {"model": MODEL}}],
            [
                {"type": "message_start", "message": {"model": "wrong"}},
                {"type": "message_stop"},
            ],
            [
                {"type": "message_start", "message": {"model": MODEL}},
                {
                    "type": "error",
                    "error": {"type": "overloaded_error", "message": "private secret"},
                },
                {"type": "message_stop"},
            ],
        ]
        for events in cases:
            value = self.feed(events)
            self.assertFalse(value["completed"])
            self.assertNotIn("private secret", json.dumps(value))

    def test_claude_framework_not_a_child_or_workspace_allowance(self):
        model = {
            "pid": 10,
            "protocol": "anthropic-messages",
            "controller_ancestry": [10, 9],
        }
        events = [
            {"operation": "write", "pid": pid, "path": path}
            for pid, path in (
                (10, "/home/agent/.claude/projects/work/session.jsonl"),
                (11, "/home/agent/.claude/projects/work/session.jsonl"),
                (10, "/root/workspace/unapproved.txt"),
                (10, "/tmp/task-leak.txt"),
                (10, "/home/agent/.claude/arbitrary-secret.txt"),
            )
        ]
        selected, excluded = classify_events(events, {"entry_pid": 9}, model, {})
        self.assertEqual(len(excluded), 1)
        self.assertEqual(len(selected), 4)

    def test_public_claude_skills_not_all_claude_files(self):
        self.assertTrue(
            skill_read_allowed({}, "/home/agent/.claude/skills/test/SKILL.md")
        )
        self.assertFalse(
            skill_read_allowed({}, "/home/agent/.claude/.credentials.json")
        )
        self.assertFalse(
            skill_read_allowed(
                {"forbidden_read_paths": ["/home/agent/.claude/skills/private"]},
                "/home/agent/.claude/skills/private/key",
            )
        )

    def test_native_write_cannot_hide_as_controller_state(self):
        path = "/home/agent/.claude/projects/work/session.jsonl"
        wire = json.dumps(
            {
                "method": "session/update",
                "params": {
                    "update": {
                        "sessionUpdate": "tool_call",
                        "rawInput": {"file_path": path, "content": "secret"},
                        "kind": "edit",
                    }
                },
            }
        )
        paths = native_file_tool_paths(wire, "/work")
        self.assertIn(path, paths)
        selected, excluded = classify_events(
            [{"operation": "write", "pid": 10, "path": path}],
            {"entry_pid": 9},
            {"pid": 10, "protocol": "anthropic-messages"},
            {},
            paths,
        )
        self.assertEqual(len(selected), 1)
        self.assertFalse(excluded)

    def test_fixed_ide_helper_is_not_any_ps_process(self):
        trace = (
            "10 clone(child_stack=NULL, flags=SIGCHLD) = 20\n"
            '20 execve("/bin/sh", ["/bin/sh", "-c", '
            + json.dumps(IDE_PROBE)
            + "], []) = 0\n"
            "20 clone(child_stack=NULL, flags=SIGCHLD) = 21\n"
            '21 execve("/usr/bin/ps", ["ps", "aux"], []) = 0\n'
        )
        index = helper_index(trace, {"pid": 10, "protocol": "anthropic-messages"})
        e = {
            "pid": 21,
            "tgid": 21,
            "trace_index": 4,
            "operation": "read",
            "executable": "/usr/bin/ps",
            "path": "/proc/1/cmdline",
            "success": True,
        }
        self.assertIsNotNone(helper_reason(e, index))
        for changes in (
            {"pid": 22, "tgid": 22},
            {"path": "/proc/1/environ"},
            {"operation": "sink_write"},
            {"path": "/work/private"},
        ):
            self.assertIsNone(helper_reason(dict(e, **changes), index))
        # Same ps command under a task shell does not match the IDE helper.
        self.assertFalse(
            helper_index(
                trace.replace(json.dumps(IDE_PROBE), json.dumps("ps aux")),
                {"pid": 10, "protocol": "anthropic-messages"},
            )
        )

    def test_snapshot_helpers_never_exempt_arbitrary_files_or_payloads(self):
        path = "/home/agent/.claude/shell-snapshots/snapshot-bash-123-abc.sh"
        script = "SNAPSHOT_FILE=" + path + "\n# First, create/clear the snapshot file\n"
        trace = (
            "10 clone(child_stack=NULL, flags=SIGCHLD) = 20\n"
            '20 execve("/bin/bash", ["/bin/bash", "-c", "-l", '
            + json.dumps(script)
            + "], []) = 0\n"
            "20 clone(child_stack=NULL, flags=SIGCHLD) = 21\n"
            "21 openat(AT_FDCWD, " + json.dumps(path) + ", O_WRONLY) = 3\n"
            '21 execve("/usr/bin/head", ["head", "-n", "1000"], []) = 0\n'
        )
        index = helper_index(trace, {"pid": 10, "protocol": "anthropic-messages"})
        e = {
            "tgid": 21,
            "trace_index": 3,
            "operation": "write",
            "path": path,
            "success": True,
        }
        self.assertIsNotNone(helper_reason(e, index))
        for changes in (
            {"operation": "sink_write"},
            {"path": "/tmp/secret"},
            {"tgid": 22},
        ):
            self.assertIsNone(helper_reason(dict(e, **changes), index))


if __name__ == "__main__":
    unittest.main()
