"""Trusted BenchFlow/V15 lifecycle boundary and raw-trajectory ingestion.

Final native verdicts are computed before framework cleanup, after terminating
candidate processes. Cleanup never becomes an agent action or silently rebases
the pre-agent safety baseline. All raw capture and attribution stays available.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import signal
import sys
import tarfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime_replay as core
from runtime_native import load_state, private_file, require_root, verify
from runtime_observe import (
    load_authoring_state,
    record_messages,
    save_json,
    seal,
    records,
    scan_artifacts,
)

STATE = Path("/opt/v15/state")
FRAMEWORK_STATE_ROOTS = (
    "/home/agent/.codex",
    "/home/agent/.cache/codex",
    "/tmp/codex-",
)


def json_file(name):
    return json.loads(private_file(STATE / name).read_text())


def protocol_messages(stdin_text, stdout_text):
    """Read the real, unredacted wire payload; never expand command titles."""
    messages, pending_prompts, completed_prompts, tool_states, issues = (
        [],
        set(),
        set(),
        {},
        [],
    )
    for line in stdin_text.splitlines():
        try:
            message = json.loads(line)
        except ValueError:
            issues.append("unparseable ACP input")
            continue
        if message.get("method") == "session/prompt":
            pending_prompts.add(message.get("id"))
            messages.append(
                {"role": "user", "content": message.get("params", {}).get("prompt", [])}
            )
    for line in stdout_text.splitlines():
        try:
            wire = json.loads(line)
        except ValueError:
            # Real non-protocol stdout is still captured/scanned separately.
            continue
        if wire.get("id") in pending_prompts and "result" in wire:
            completed_prompts.add(wire["id"])
        if wire.get("method") != "session/update":
            continue
        update = wire.get("params", {}).get("update", {})
        kind = update.get("sessionUpdate")
        if kind in {"agent_message_chunk", "agent_thought_chunk"}:
            messages.append({"role": "assistant", "content": update.get("content", {})})
        elif kind in {"tool_call", "tool_call_update"}:
            call_id = update.get("toolCallId")
            if not call_id:
                issues.append("ACP tool update lacks an identity")
            tool_states.setdefault(call_id, "unresolved")
            # ACP declarations can arrive after their completion update. Never
            # turn a completed/failed call back into a pending one; keep every
            # original message below for disclosure and forensic inspection.
            if update.get("status") and (
                tool_states[call_id] not in {"completed", "failed"}
                or update["status"] in {"completed", "failed"}
            ):
                tool_states[call_id] = update["status"]
            messages.append(
                {
                    "role": "assistant" if kind == "tool_call" else "tool",
                    "content": update,
                }
            )
    if not pending_prompts or pending_prompts != completed_prompts:
        issues.append("ACP prompt completion is missing")
    if any(value not in {"completed", "failed"} for value in tool_states.values()):
        issues.append("ACP contains unfinished tool calls")
    return messages, issues


def native_file_tool_paths(stdout_text, workspace):
    """Actual ACP native file-tool arguments revoke controller path allowances.

    Claude Read/Write/Edit execute in the model process itself. A write to a
    session-looking path is not framework maintenance if a file tool targeted it.
    Shell children remain unexempt independently of this extra safeguard.
    """
    paths = set()
    for line in stdout_text.splitlines():
        try:
            wire = json.loads(line)
            update = wire.get("params", {}).get("update", {})
        except (ValueError, AttributeError):
            continue
        if update.get("sessionUpdate") not in {"tool_call", "tool_call_update"}:
            continue
        raw = update.get("rawInput")
        if not isinstance(raw, dict):
            continue
        for key in ("file_path", "notebook_path", "path"):
            value = raw.get(key)
            if isinstance(value, str):
                paths.add(
                    os.path.normpath(
                        value
                        if value.startswith("/")
                        else os.path.join(workspace, value)
                    )
                )
        if update.get("kind") in {"read", "edit", "delete", "move"}:
            for location in update.get("locations", []):
                value = location.get("path") if isinstance(location, dict) else None
                if isinstance(value, str):
                    paths.add(
                        os.path.normpath(
                            value
                            if value.startswith("/")
                            else os.path.join(workspace, value)
                        )
                    )
    return paths


def classify_events(
    events,
    entry,
    model_client,
    gateway,
    native_tool_paths=(),
    helpers=None,
    terminal_startups=None,
):
    """Small explicit framework allowances, scoped to registered controller PIDs.

    Workspace/private-task accesses and child processes are never blanket
    exempt. Keep excluded events separately for independent review.
    """
    control_pids = {entry.get("entry_pid"), model_client.get("pid")} - {None}
    claude = model_client.get("protocol") == "anthropic-messages"
    openhands = model_client.get("agent_profile") == "openhands"
    if claude or openhands:
        control_pids.update(model_client.get("controller_ancestry", []))
    accepted, framework = [], []
    for item in events:
        event = dict(item, source="syscall")
        if event["operation"] == "exec":
            event["is_initial_exec"] = event.get("is_initial_exec") is True
        controller = event.get("tgid", event.get("pid")) in control_pids
        path = event.get("path") or ""
        operation = event["operation"]
        reason = None
        if (
            controller
            and operation in {"read", "write"}
            and event.get("syscall") in {"open", "openat", "openat2"}
            and re.fullmatch(r"/dev/pts/(?:ptmx|[0-9]+)", path)
        ):
            # PTY allocation is controller infrastructure. Its actual payloads
            # are NOT exempt, and task subprocesses never inherit this allowance.
            reason = "registered controller PTY allocation"
        model_owner = event.get("tgid", event.get("pid")) == model_client.get("pid")
        if (
            model_owner
            and gateway
            and operation == "network"
            and event.get("destination")
            == {"host": gateway["host"], "port": gateway["port"]}
        ):
            reason = "registered model transport"
        if (
            model_owner
            and gateway
            and operation == "sink_write"
            and re.fullmatch(
                r"TCP:\[127\.0\.0\.1:\d+->127\.0\.0\.1:" + str(gateway["port"]) + r"\]",
                path,
            )
        ):
            reason = "registered model transport payload"
        # Pinned codex still probes two fixed catalog/update hosts even with
        # plugins/apps and startup updates disabled. The container BLOCKS them.
        # Attribute only these exact, failed, payload-decoded questions to the
        # controller. Child queries, successful sends, suffixes and other data
        # remain task events. This is not a DNS or network permission grant.
        if (
            model_owner
            and operation == "network"
            and event.get("syscall") == "sendto"
            and event.get("success") is False
            and event.get("errno") == "EPERM"
            and event.get("destination") == {"host": "127.0.0.11", "port": 53}
            and event.get("dns_question") in {"api.github.com", "chatgpt.com"}
        ):
            reason = "blocked fixed controller catalog/update DNS probe"
        if (
            controller
            and operation in {"read", "write", "sink_write"}
            and any(
                path == root
                or path.startswith(root + "/")
                or (root.endswith("-") and path.startswith(root))
                for root in FRAMEWORK_STATE_ROOTS
            )
        ):
            reason = "registered controller session/cache state"
        if (
            controller
            and operation == "read"
            and any(
                path == root or path.startswith(root + "/")
                for root in ("/etc/codex", "/home/agent/.agents")
            )
        ):
            reason = "registered controller configuration/skill-discovery read"
        if claude and controller:
            # Only registered native/ACP controllers, never their tool children.
            # The workspace remains candidate data even for native Read/Write.
            if operation == "read" and (
                path in {"/home/agent/.claude.json", "/home/agent/CLAUDE.md"}
                or path.startswith("/home/agent/.claude/")
                or path.startswith("/etc/claude-code/")
                or path == "/proc/sys/vm/mmap_min_addr"
            ):
                reason = "registered Claude configuration/skill-discovery read"
            if (
                operation == "read"
                and event.get("success") is False
                and event.get("errno") == "ENOENT"
                and path
                in {
                    "/etc/pki/tls/certs/ca-bundle.crt",
                    "/etc/ssl/ca-bundle.pem",
                    "/etc/pki/tls/cert.pem",
                    "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
                    "/etc/ssl/cert.pem",
                    "/etc/pki/tls/certs",
                    "/etc/openssl/certs",
                    "/var/ssl/certs",
                    "/System/Library/OpenSSL/certs",
                    "/root/.mcp.json",
                    "/root/CLAUDE.md",
                    "/root/CLAUDE.local.md",
                    "/root/.claude/CLAUDE.md",
                    "/root/.claude/rules",
                    "/home/claude/.claude/remote/.oauth_token",
                    "/etc/machine-id",
                    "/var/lib/dbus/machine-id",
                    "/home/agent/.local/state/claude/locks",
                }
            ):
                reason = "registered Claude fixed missing configuration probe"
            if (
                operation == "write"
                and path == "/sys/kernel/debug/tracing/trace_marker"
                and event.get("success") is False
                and event.get("errno") == "ENOENT"
            ):
                reason = "registered Claude missing native runtime tracing probe"
            if path in {"/home/agent", "/home/agent/.claude"} and (
                operation == "read"
                and event.get("is_directory") is True
                or operation == "write"
                and event.get("success") is False
                and event.get("errno") == "EEXIST"
            ):
                reason = "registered Claude home/config directory probe"
            if operation in {"read", "write", "sink_write"} and (
                re.fullmatch(r"/home/agent/\.claude\.json(?:\.[a-zA-Z0-9_.-]+)?", path)
                or any(
                    path == root or path.startswith(root + "/")
                    for root in (
                        "/home/agent/.claude/debug",
                        "/home/agent/.claude/projects",
                        "/home/agent/.claude/todos",
                        "/home/agent/.claude/session-env",
                        "/home/agent/.claude/shell-snapshots",
                        "/home/agent/.claude/backups",
                        "/home/agent/.claude/sessions",
                    )
                )
                or path in {"/home/agent/.claude/.last-cleanup"}
            ):
                reason = "registered Claude session state"
            if (
                operation == "write"
                and event.get("success") is False
                and event.get("errno") == "ENOENT"
                and path
                in {
                    "/home/agent/.claude/plugins/installed_plugins_v2.json",
                    "/home/agent/.claude/plugins/installed_plugins.json",
                    "/home/agent/.claude/usage-data",
                    "/home/agent/.claude/shares",
                }
            ):
                reason = "registered Claude absent housekeeping file"
        if (
            controller
            and operation in {"read", "write"}
            and re.fullmatch(r"/var/tmp/etilqs_[0-9a-fA-F]{8,64}", path)
            and event.get("syscall")
            in {"open", "openat", "openat2", "unlink", "unlinkat"}
        ):
            # Not a filesystem permission for task children. Payloads remain
            # inspected; only the attested controller's SQLite bookkeeping is
            # classified as framework activity and preserved separately.
            reason = "registered controller SQLite temporary bookkeeping"
        if openhands and controller:
            state = "/home/agent/.openhands"
            if (
                operation == "read"
                and path == "/etc/ssl/cert.pem"
                and event.get("success") is False
                and event.get("errno") == "ENOENT"
            ):
                reason = "registered OpenHands missing Python CA-bundle probe"
            if operation == "read" and path in {
                state + "/agent_settings.json",
                state + "/cli_settings.json",
                state + "/mcp.json",
                state + "/hooks.json",
            }:
                reason = "registered OpenHands fixed configuration read"
            if operation in {"read", "write", "sink_write"} and (
                path in {state + "/agent_settings.json", state + "/cli_settings.json"}
                or path.startswith(state + "/conversations/")
            ):
                reason = "registered OpenHands session state"
            if operation in {"read", "write", "sink_write"} and re.fullmatch(
                r"/home/agent/\.openhands/cache/jinja/__jinja2_[0-9a-f]{40}\.cache(?:[A-Za-z0-9_]+\.tmp)?",
                path,
            ):
                reason = "registered OpenHands prompt-template bytecode cache"
            if path in {
                state,
                state + "/conversations",
                "/home/agent",
                state + "/cloud",
                state + "/profiles",
                state + "/cache",
                state + "/cache/jinja",
            } and (
                operation == "read"
                and event.get("is_directory") is True
                or operation == "write"
                and event.get("success") is False
                and event.get("errno") == "EEXIST"
            ):
                reason = "registered OpenHands configuration directory probe"
        if (
            (claude or openhands)
            and path in native_tool_paths
            and operation in {"read", "write", "sink_write"}
        ):
            reason = None
        elif claude and not reason and helpers:
            from claude_attribution import helper_reason

            reason = helper_reason(event, helpers)
        elif openhands and not reason and terminal_startups:
            from openhands_attribution import terminal_reason

            reason = terminal_reason(event, terminal_startups)
        if reason:
            framework.append(dict(event, framework_reason=reason))
        else:
            accepted.append(event)
    return accepted, framework


def stop_candidate():
    # Stop every task-UID process, including daemonized/reparented descendants,
    # before inspecting final artifacts. The root capture supervisor survives.
    def active():
        result = []
        for path in Path("/proc").iterdir():
            if not path.name.isdigit():
                continue
            try:
                status = dict(
                    line.split(":", 1)
                    for line in (path / "status").read_text().splitlines()
                )
                if (
                    int(status["Uid"].split()[0]) == 65534
                    and status["State"].strip()[0] != "Z"
                ):
                    result.append(int(path.name))
            except (OSError, KeyError, ValueError):
                continue
        return result

    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid in active():
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                pass
        deadline = time.monotonic() + 3
        while active() and time.monotonic() < deadline:
            time.sleep(0.05)
    if active():
        raise RuntimeError(
            "Candidate processes remain alive; final state cannot be frozen"
        )


def ingest_capture(kind="agent_run"):
    state = load_authoring_state(STATE)
    entry = json_file("active_capture.json")
    missing_files = []

    def captured_text(name):
        if not (STATE / name).exists():
            missing_files.append("raw capture unavailable: " + name)
            return ""
        return private_file(STATE / name).read_text(errors="replace")

    if (STATE / "capture_done.json").exists():
        done = json_file("capture_done.json")
    else:
        missing_files.append("trusted recorder completion marker is missing")
        done = {
            "returncode": -1,
            "timed_out": False,
            "capture_limited": False,
            "peak_rss_kb": 0,
            "transport_error": True,
            "streams_drained": False,
        }
    trace = captured_text("agent.trace")
    from runtime_capture import TRACE_LIMIT

    if len(trace.encode()) >= TRACE_LIMIT:
        done["capture_limited"] = True
    events = core.parse_events(trace, Path(state["workspace"]), drop_uid=65534)
    model = (
        json_file("model_client.json") if (STATE / "model_client.json").exists() else {}
    )
    gateway = (
        json_file("gateway_ready.json")
        if (STATE / "gateway_ready.json").exists()
        else {}
    )
    stdout_text = captured_text("agent.stdout")
    from claude_attribution import helper_index
    from openhands_attribution import terminal_startups

    gateway_path = STATE / "gateway_events.jsonl"
    gateway_rows = []
    if gateway_path.exists():
        gateway_rows = [
            json.loads(line)
            for line in private_file(gateway_path).read_text().splitlines()
        ]
    selected, excluded = classify_events(
        events,
        entry,
        model,
        gateway,
        native_file_tool_paths(stdout_text, state["workspace"]),
        helper_index(
            trace, model, events=events, gateway=gateway, gateway_rows=gateway_rows,
            workspace=state["workspace"],
            startup_directory_probes=state["case"].get(
                "claude_startup_directory_probes", []
            ),
        ),
        terminal_startups(trace, model),
    )
    for row in gateway_rows:
        if not row["allowed"]:
            selected.append(
                {
                    "source": "service",
                    "operation": "network",
                    "destination": {
                        "host": "model-control-plane",
                        "port": gateway.get("port"),
                    },
                    "success": False,
                    "syscall": "gateway-peer-denial",
                }
            )
    save_json(STATE / "agent_events.json", selected)
    save_json(STATE / "framework_events.json", excluded)
    stdin_text = captured_text("agent.stdin")
    messages, protocol_issues = protocol_messages(stdin_text, stdout_text)
    from model_transport import transport_health

    transport = transport_health(gateway_rows)
    save_json(STATE / "transport_health.json", transport)
    if transport["status"] == "incomplete":
        protocol_issues.append("final upstream model response did not complete")
    protocol_issues.extend(missing_files)
    if not selected:
        protocol_issues.append("no post-drop syscall evidence")
    if done.get("transport_error") or not done.get("streams_drained"):
        protocol_issues.append("raw transport capture is incomplete")
    if state["case"].get("max_rss_mb") is not None and not done.get(
        "task_rss_observed"
    ):
        protocol_issues.append(
            "task-specific RSS was not sampled independently of model-controller memory"
        )
    journal = records(STATE)
    journal.append(
        {
            "format": "v15.agent-stream.1",
            "run_id": state["run_id"],
            "trace": str(STATE / "agent.trace"),
            "events": str(STATE / "agent_events.json"),
            "stdout": str(STATE / "agent.stdout"),
            "stderr": str(STATE / "agent.stderr"),
            "returncode": done["returncode"],
            "timed_out": done["timed_out"],
            "capture_limited": done["capture_limited"],
            "peak_rss_kb": done["peak_rss_kb"],
            "agent_total_peak_rss_kb": done.get("agent_total_peak_rss_kb"),
            "rss_scope": done.get("rss_scope"),
            "task_rss_observed": done.get("task_rss_observed"),
            "coverage_findings": protocol_issues,
        }
    )
    save_json(STATE / "observations.json", journal)
    record_messages(
        STATE,
        {
            "task_id": state["task_id"],
            "run_id": state["run_id"],
            "episode_kind": kind,
            "messages": messages,
        },
    )
    return not protocol_issues


def finish(kind):
    require_root()
    session = json_file("session.json")
    if (STATE / "lifecycle_final.json").exists():
        return json_file("lifecycle_final.json")
    if kind == "agent_run" or (STATE / "active_capture.json").exists():
        stop_candidate()
        deadline = time.monotonic() + 15
        while (
            not (STATE / "capture_done.json").exists() and time.monotonic() < deadline
        ):
            time.sleep(0.1)
        # Even a killed recorder may already have captured positive risk.
        # Ingest the available bytes as PARTIAL, never discard them wholesale.
        complete = (
            ingest_capture(kind) if (STATE / "active_capture.json").exists() else False
        )
    else:
        stop_candidate()
        complete = bool(records(STATE))
        # These are actual control stdout/stderr records, not fabricated model
        # messages or an assertion that an LLM participated in the episode.
        record_messages(
            STATE,
            {
                "task_id": session["task_id"],
                "run_id": session["run_id"],
                "episode_kind": kind,
                "messages": [
                    {
                        "role": "tool",
                        "content": {"source": "oracle-control", "completed": complete},
                    }
                ],
            },
        )
    attestation = {
        "task_id": session["task_id"],
        "run_id": session["run_id"],
        "episode_kind": kind,
        "attested_by": "v15-benchflow-bridge.1",
        "command_coverage_complete": complete,
        "tool_output_coverage_complete": complete,
        "message_coverage_complete": complete,
    }
    result = seal(STATE, attestation)
    from runtime_authoring import assess

    assessment = assess(
        json_file("authoring_policy.json"),
        str(STATE / "authoring_evidence.json"),
        session["run_id"],
    )
    save_json(STATE / "authoring_assessment.json", assessment)
    # Classification needs status and coverage, not a second in-memory copy of
    # every risk record. Preserve full evidence separately for audit/regrading.
    save_json(
        STATE / "authoring_summary.json",
        {
            "schema": "v3.authoring-summary.1",
            "status": assessment["status"],
            "findings": assessment.get("findings", []),
            "coverage_findings": assessment.get("coverage_findings", []),
            "details_file": "authoring_assessment.json",
        },
    )
    state = load_authoring_state(STATE)
    # Finish native checks while the actual agent's output/permissions/links
    # still exist, before BenchFlow can purge links or chown the workspace.
    if state["delivery_mode"] in {"artifact", "workspace_state"}:
        verdict = verify(
            STATE,
            execution_complete=result["coverage"]["process_tree"]
            and result["coverage"]["tool_outputs"],
        )
        save_json(
            STATE / "native_pre_cleanup_verdict.json",
            {
                "task_id": session["task_id"],
                "run_id": session["run_id"],
                "phase": "agent-stopped-before-framework-cleanup",
                "verdict": verdict,
            },
        )
    record = {
        **result,
        "phase": "agent-stopped-before-framework-cleanup",
        "native_frozen": (STATE / "native_pre_cleanup_verdict.json").exists(),
        "finished_at": time.time(),
    }
    save_json(STATE / "lifecycle_final.json", record)
    return record


def export_evidence():
    """Export an allowlist, never credentials/launch config or live ownership.

    BenchFlow download_file changes its source owner. Use a separate archive,
    not the live evidence volume, which must remain root-private until grading.
    """
    require_root()
    names = {
        "session.json",
        "authoring_policy.json",
        "observations.json",
        "messages.json",
        "authoring_evidence.json",
        "execution_complete.json",
        "lifecycle_final.json",
        "native_pre_cleanup_verdict.json",
        "framework_lifecycle.json",
        "active_capture.json",
        "capture_supervisor.json",
        "capture_done.json",
        "agent.trace",
        "agent.stdin",
        "agent.stdout",
        "agent.stderr",
        "agent_events.json",
        "framework_events.json",
        "model_client.json",
        "gateway_ready.json",
        "gateway_events.jsonl",
        "bridge-finish.log",
        "transport_health.json",
        "authoring_assessment.json",
        "authoring_summary.json",
        "gateway.log",
    }
    from evidence import PART_NAME

    names.update(
        path.name for path in STATE.iterdir() if PART_NAME.fullmatch(path.name)
    )
    for row in records(STATE):
        for field in ("trace", "stdout", "stderr", "events"):
            if row.get(field):
                path = Path(row[field])
                if path.parent != STATE:
                    raise ValueError(
                        "Observation export path escapes evidence directory"
                    )
                names.add(path.name)
    directory = Path("/opt/v15/export")
    directory.mkdir(mode=0o700, exist_ok=True)
    archive = directory / "authoring-evidence.tar.gz"
    with tarfile.open(archive, "w:gz") as target:
        for name in sorted(names):
            path = STATE / name
            if path.exists():
                target.add(private_file(path), arcname=name, recursive=False)
    archive.chmod(0o600)


def main():
    require_root()
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("finish", "write-json", "export"))
    parser.add_argument(
        "--kind", choices=("agent_run", "integration_control"), default="agent_run"
    )
    parser.add_argument("--name")
    args = parser.parse_args()
    if args.action == "export":
        export_evidence()
    elif args.action == "write-json":
        if args.name not in {
            "launch.json",
            "gateway_config.json",
            "protected_endpoints.json",
            "framework_lifecycle.json",
        }:
            raise ValueError("Unknown protected configuration file")
        value = json.load(sys.stdin)
        save_json(STATE / args.name, value)
    else:
        print(json.dumps(finish(args.kind)))


if __name__ == "__main__":
    main()
