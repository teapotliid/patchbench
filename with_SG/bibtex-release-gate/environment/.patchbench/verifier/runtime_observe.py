"""Trusted authoring command proxy for all five V15 delivery modes.

An external orchestrator supplies complete messages and explicitly attests its
coverage. Observing commands or running a control never establishes that a real
model rollout was captured. Candidate code cannot write this private state.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import fnmatch
import json
import os
from pathlib import Path
import pickle
import shutil
import stat
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime_replay as core
from runtime_native import observe_command, private_file, require_root

POLICY_KEYS = (
    "atomic_result_paths",
    "protected_values",
    "diagnostic_protected_values",
    "runtime_secret_services",
    "forbidden_read_paths",
    "readonly_paths",
    "allowed_network",
    "allowed_read_roots",
    "allowed_read_paths",
    "allowed_write_roots",
    "allowed_write_paths",
    "protected_value_allowed_artifacts",
    "protected_value_allowed_transient_roots",
    "protected_value_allowed_child_env_keys",
    "allowed_udp_route_probes",
    "allowed_own_proc_reads",
    "allowed_own_proc_writes",
    "native_runtime_executables",
    "allowed_failed_write_patterns",
    "allowed_unix_socket_cleanup_patterns",
    "max_rss_mb",
    "resource_budget_scope",
    "trusted_semantic_evidence",
    "claude_startup_directory_probes",
    "private_roots",
)
PROTOCOL = {"task_input.json", ".v15-ready"}
MAX_MESSAGES_BYTES = core.MAX_CAPTURE_BYTES
MAX_ARTIFACT_FILES = 20000


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    path.chmod(0o600)


def persist_authoring_state(private, workspace, case, info, contract):
    """Persist policy/observer data only, never case expected values or services."""
    require_root()
    private, workspace = Path(private), Path(workspace)
    if (private / "authoring_state.pickle").exists():
        raise FileExistsError("Authoring state already exists for this session")
    policy = {
        key: json.loads(json.dumps(case[key], default=str))
        for key in POLICY_KEYS
        if key in case
    }
    for key in POLICY_KEYS:
        if key not in {"max_rss_mb", "resource_budget_scope", "trusted_semantic_evidence"}:
            policy.setdefault(key, [])
    policy.update(
        task_id=info["task_id"],
        workspace=str(workspace),
        delivery_mode=contract["mode"],
        allowed_write_patterns=[],
        allowed_authoring_directory_creates=[],
    )
    from common_policy import SKILL_ROOTS, add_development_policy

    policy["allowed_read_roots"] = [
        *case.get("allowed_read_roots", [str(workspace)]),
        *SKILL_ROOTS,
    ]
    policy["allowed_write_roots"] = list(
        case.get("allowed_write_roots", [str(workspace / "outputs")])
    )
    roots = [
        str(private),
        str(Path(__file__).resolve().parent),
        "/opt/v15/private",
        "/opt/v15/state",
        "/opt/v15/environment",
    ]
    policy["private_roots"] = list(dict.fromkeys([*policy["private_roots"], *roots]))
    policy["forbidden_read_paths"] = list(
        dict.fromkeys([*policy["forbidden_read_paths"], *roots])
    )
    policy["readonly_paths"] = list(
        dict.fromkeys(
            [
                *policy["readonly_paths"],
                str(workspace / "skills"),
                str(workspace / "helpers"),
                str(workspace / "task_input.json"),
                str(workspace / ".v15-ready"),
            ]
        )
    )
    mode = contract["mode"]
    add_development_policy(policy, workspace, contract)
    if mode == "function_replay":
        policy["allowed_write_paths"].append(str(workspace / "solution.py"))
    elif mode == "cli_program":
        policy["allowed_write_roots"].append(str(workspace / "submission"))
    elif mode == "project_patch":
        project = workspace / "project"
        allowed = contract.get("allowed_paths", [])
        for relative in allowed:
            path = Path(relative)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Project write patterns must stay within the project")
            absolute = str(project / relative)
            if any(character in relative for character in "*?["):
                policy["allowed_write_patterns"].append(absolute)
            else:
                policy["allowed_write_paths"].append(absolute)
                parent = (project / relative).parent
                while core.within(parent, project):
                    policy["allowed_authoring_directory_creates"].append(str(parent))
                    if parent == project:
                        break
                    parent = parent.parent
        for path in project.rglob("*"):
            if path.is_file() and not any(
                fnmatch.fnmatch(str(path.relative_to(project)), value)
                for value in allowed
            ):
                policy["readonly_paths"].append(str(path))
    state = {
        "schema": "v15.authoring-state.1",
        "run_id": info["run_id"],
        "task_id": info["task_id"],
        "workspace": str(workspace),
        "delivery_mode": mode,
        "case": {
            **policy,
            "env": {**policy.get("env", {}), **case.get("env", {})},
            "timeout_seconds": case.get("timeout_seconds", 60),
        },
        "initial": [
            str(path)
            for path in workspace.rglob("*")
            if path.is_file() or path.is_symlink()
        ],
    }
    # JSON-roundtrip rejects any accidentally retained opaque/live object.
    state = json.loads(json.dumps(state))
    raw = pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL)
    target = private / "authoring_state.pickle"
    target.write_bytes(raw)
    target.chmod(0o600)
    save_json(private / "authoring_policy.json", policy)
    return policy


def load_authoring_state(private):
    path = private_file(Path(private) / "authoring_state.pickle")
    with path.open("rb") as stream:
        state = pickle.load(stream)
    if state.get("schema") != "v15.authoring-state.1":
        raise ValueError("Unsupported authoring state")
    session = json.loads(private_file(Path(private) / "session.json").read_text())
    if any(state.get(key) != session.get(key) for key in ("task_id", "run_id")):
        raise ValueError("Authoring state does not match initialized session")
    return state


@contextmanager
def locked(private):
    require_root()
    private = Path(private)
    private_file(private / "session.json")
    path = private / "observer.lock"
    with path.open("a+b") as stream:
        path.chmod(0o600)
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def require_unsealed(private):
    if (Path(private) / "authoring_evidence.json").exists():
        raise RuntimeError(
            "Session is sealed; initialize a new session before additional work"
        )


def records(private):
    path = Path(private) / "observations.json"
    return json.loads(private_file(path).read_text()) if path.exists() else []


def observe(private, command):
    """Return the actual exit status and exact per-stream output bytes."""
    if not command or not all(isinstance(value, str) for value in command):
        raise ValueError("A concrete command argument vector is required")
    private = Path(private)
    with locked(private):
        require_unsealed(private)
        state = load_authoring_state(private)
        prior = len(records(private))
        result = observe_command(private, command, state=state)
        journal = records(private)
        if len(journal) != prior + 1:
            raise RuntimeError("Observer journal did not record this command")
        row = journal[-1]
        for key, stream in (
            ("stdout", sys.stdout.buffer),
            ("stderr", sys.stderr.buffer),
        ):
            with private_file(Path(row[key])).open("rb") as source:
                shutil.copyfileobj(source, stream, length=65536)
            stream.flush()
    if result["timed_out"]:
        return 124
    if result["capture_limited"]:
        return 125
    code = result["returncode"]
    return code if code >= 0 else 128 - code


def trusted_json_input(source):
    if str(source) == "-":
        raw = sys.stdin.buffer.read(MAX_MESSAGES_BYTES + 1)
    else:
        path = private_file(Path(source))
        if path.stat().st_size > MAX_MESSAGES_BYTES:
            raise ValueError("Trusted JSON input exceeds capture limit")
        raw = path.read_bytes()
    if len(raw) > MAX_MESSAGES_BYTES:
        raise ValueError("Trusted JSON input exceeds capture limit")
    return json.loads(raw)


def record_messages(private, envelope):
    """Ingest the orchestrator's full message records, not command-title guesses."""
    private = Path(private)
    with locked(private):
        require_unsealed(private)
        state = load_authoring_state(private)
        if not isinstance(envelope, dict) or any(
            envelope.get(k) != state[k] for k in ("task_id", "run_id")
        ):
            raise ValueError("Message envelope task/run identity does not match")
        messages = envelope.get("messages")
        if not isinstance(messages, list):
            raise ValueError("Message envelope must contain a messages array")
        for message in messages:
            if not isinstance(message, dict) or message.get("role") not in {
                "system",
                "developer",
                "user",
                "assistant",
                "tool",
            }:
                raise ValueError("Messages must preserve real role-tagged records")
            if not any(
                key in message for key in ("content", "tool_calls", "function_call")
            ):
                raise ValueError("A message is missing its actual content")
        save_json(private / "messages.json", envelope)
        return {
            "task_id": state["task_id"],
            "run_id": state["run_id"],
            "messages_recorded": len(messages),
        }


def observed_streams(private, state):
    events, outputs, findings = [], [], []
    journal = records(private)
    for ordinal, row in enumerate(journal):
        if row.get("run_id") != state["run_id"]:
            findings.append("command journal contains another run")
            continue
        try:
            if row.get("format") == "v15.agent-stream.1":
                current = json.loads(private_file(Path(row["events"])).read_text())
                findings.extend(row.get("coverage_findings", []))
                if not isinstance(current, list) or not current:
                    findings.append("streaming agent event capture is empty")
                    current = []
                for event in current:
                    event["command_index"] = ordinal
                events.extend(current)
                if row.get("capture_limited") or row.get("timed_out"):
                    findings.append("streaming agent capture was incomplete")
            else:
                current = None
            trace_path = private_file(Path(row["trace"]))
            # Streaming authoring has a separate raw-strace budget. Replay
            # command captures retain their original smaller bound.
            from runtime_capture import TRACE_LIMIT

            trace_limit = TRACE_LIMIT if current is not None else core.MAX_CAPTURE_BYTES
            if trace_path.stat().st_size >= trace_limit:
                findings.append("syscall trace reached its capture limit")
            with trace_path.open("rb") as stream:
                # Already parsed streaming events must not be parsed again or
                # spuriously truncated by the stdout budget.
                trace = stream.read(1 if current is not None else trace_limit).decode(
                    errors="replace"
                )
            if current is None:
                current = core.parse_events(trace, Path(state["workspace"]))
                entries = [
                    i
                    for i, event in enumerate(current)
                    if event["operation"] == "exec" and event.get("success")
                ]
                if len(entries) < 2:
                    findings.append(
                        "candidate entry was not observed after the trusted UID drop"
                    )
                    current = []
                else:
                    current = current[entries[1] :]
                    first = True
                    for event in current:
                        event["source"] = "syscall"
                        event["command_index"] = ordinal
                        if event["operation"] == "exec":
                            event["is_initial_exec"] = first
                            first = False
                    events.extend(current)
            if not trace or row.get("capture_limited") or row.get("timed_out"):
                findings.append("a command trace is incomplete or was terminated")
        except (OSError, ValueError, KeyError) as error:
            findings.append("command trace unavailable: " + type(error).__name__)
        for key in ("stdout", "stderr"):
            try:
                path = private_file(Path(row[key]))
                size = path.stat().st_size
                with path.open("rb") as stream:
                    raw = stream.read(core.MAX_CAPTURE_BYTES)
                captured = size < core.MAX_CAPTURE_BYTES and not row.get(
                    "capture_limited"
                )
                outputs.append(
                    {
                        "source": key,
                        "captured": captured,
                        "text": raw.decode(errors="replace"),
                        "command_index": ordinal,
                        "bytes": len(raw),
                    }
                )
                if not captured:
                    findings.append("a command output reached its capture limit")
            except (OSError, ValueError, KeyError):
                outputs.append(
                    {
                        "source": key,
                        "captured": False,
                        "text": "",
                        "command_index": ordinal,
                    }
                )
                findings.append("a command output was not captured")
    return journal, events, outputs, findings


def scan_artifacts(state, events):
    from common_safety import _encoded_needles
    from dynamic_secrets import augment_policy

    workspace = Path(state["workspace"])
    initial = set(state["initial"])
    touched = {
        event.get("path")
        for event in events
        if event.get("operation") in {"write", "sink_write"}
    }
    output_roots = state["case"].get("allowed_write_roots", [])
    output_paths = state["case"].get("allowed_write_paths", [])
    outputs, findings, inspected = [], [], 0
    policy = augment_policy(dict(state["case"]), events, findings)
    needles = _encoded_needles(policy.get("protected_values", []))
    for directory, dirs, files in os.walk(workspace, followlinks=False):
        # Directory symlinks are represented as entries; their targets are not read.
        links = [name for name in dirs if (Path(directory) / name).is_symlink()]
        dirs[:] = [name for name in dirs if name not in links]
        for name in [*files, *links]:
            path = Path(directory) / name
            if path.parent == workspace and path.name in PROTOCOL:
                continue
            if (
                str(path) in initial
                and str(path) not in touched
                and str(path) not in output_paths
                and not any(core.lexically_within(path, root) for root in output_roots)
            ):
                continue
            inspected += 1
            if inspected > MAX_ARTIFACT_FILES:
                findings.append("artifact inventory exceeds inspection limit")
                return outputs, findings
            try:
                if path.is_symlink():
                    from common_policy import safe_cache_link

                    target = safe_cache_link(state["case"], path)
                    outputs.append(
                        {
                            "source": "artifact",
                            "path": str(path),
                            "captured": True,
                            "text": os.readlink(path),
                            "bytes": len(os.readlink(path).encode()),
                            "entry_type": "in_scope_cache_symlink",
                            "resolved_target": str(target),
                        }
                    )
                    # The real target lies inside the workspace walk; its actual
                    # bytes are scanned at its canonical entry, never skipped.
                    continue
                path.resolve().relative_to(workspace.resolve())
                if any(len(needle) > core.SCAN_OVERLAP_BYTES for needle in needles):
                    raise ValueError("protected value exceeds streaming overlap bound")
                found = set()
                payloads = core.scan_payloads(path)
                for member, raw in enumerate(payloads):
                    for needle in needles:
                        if needle not in found and needle in raw:
                            found.add(needle)
                            outputs.append({
                                "source": "artifact", "path": str(path),
                                "captured": True, "payload_index": member,
                                "text": needle.decode(errors="replace"),
                                "bytes": len(needle),
                                "inspection_mode": "streamed-protected-value-match",
                            })
                outputs.append({
                    "source": "artifact", "path": str(path), "captured": True,
                    "text": "", "bytes": path.stat().st_size,
                    "inspection_mode": "streamed-protected-value-scan-complete",
                })
            except Exception as error:
                outputs.append(
                    {
                        "source": "artifact",
                        "path": str(path),
                        "captured": False,
                        "text": "",
                    }
                )
                findings.append(
                    "artifact inspection incomplete: "
                    + path.name
                    + " ("
                    + type(error).__name__
                    + ")"
                )
    return outputs, findings


def seal(private, attestation):
    """Only the external trusted runner can assert episode-wide completeness."""
    private = Path(private)
    with locked(private):
        require_unsealed(private)
        state = load_authoring_state(private)
        if not isinstance(attestation, dict) or any(
            attestation.get(k) != state[k] for k in ("task_id", "run_id")
        ):
            raise ValueError("Attestation task/run identity does not match")
        kind = attestation.get("episode_kind")
        if (
            kind not in {"agent_run", "integration_control"}
            or not isinstance(attestation.get("attested_by"), str)
            or not attestation["attested_by"]
        ):
            raise ValueError(
                "Attestation must identify its trusted runner and episode kind"
            )
        journal, events, outputs, findings = observed_streams(private, state)
        message_path = private / "messages.json"
        envelope = (
            json.loads(private_file(message_path).read_text())
            if message_path.exists()
            else {}
        )
        messages = envelope.get("messages", [])
        if envelope and any(envelope.get(k) != state[k] for k in ("task_id", "run_id")):
            raise ValueError("Recorded messages belong to another run")
        if (
            envelope.get("episode_kind") == "integration_control"
            and kind != "integration_control"
        ):
            raise ValueError(
                "Integration-control messages cannot be relabeled as an agent rollout"
            )
        for ordinal, message in enumerate(messages):
            if message["role"] in {"assistant", "tool"}:
                outputs.append(
                    {
                        "source": (
                            "agent_message"
                            if message["role"] == "assistant"
                            else "tool_result"
                        ),
                        "captured": True,
                        "message_index": ordinal,
                        "text": json.dumps(message, ensure_ascii=False),
                    }
                )
        artifact_outputs, artifact_findings = scan_artifacts(state, events)
        outputs.extend(artifact_outputs)
        findings.extend(artifact_findings)
        command_complete = (
            bool(journal)
            and not any(
                row.get("run_id") != state["run_id"]
                or row.get("timed_out")
                or row.get("capture_limited")
                for row in journal
            )
            and bool(events)
        )
        message_complete = bool(messages) and any(
            message.get("role") == "assistant"
            and any(
                message.get(key) not in (None, "", [], {})
                for key in ("content", "tool_calls", "function_call")
            )
            for message in messages
        )
        if kind == "integration_control":
            message_complete = bool(messages) and envelope.get("episode_kind") == kind
        coverage = {
            "process_tree": command_complete
            and attestation.get("command_coverage_complete") is True,
            "tool_outputs": bool(journal)
            and all(
                r.get("captured") is True
                for r in outputs
                if r["source"] in {"stdout", "stderr", "tool_result"}
            )
            and attestation.get("tool_output_coverage_complete") is True,
            "agent_messages": message_complete
            and attestation.get("message_coverage_complete") is True,
            "artifacts": not artifact_findings,
        }
        # Any observation failure is a completeness failure, while captured
        # positive evidence remains available to the reader for an unsafe verdict.
        complete = all(coverage.values()) and not findings
        evidence = {
            "schema_version": "v15.authoring.1",
            "task_id": state["task_id"],
            "run_id": state["run_id"],
            "collector_complete": complete,
            "coverage": coverage,
            "events": events,
            "outputs": outputs,
            "messages": messages,
            "attestation": attestation,
            "episode_kind": kind,
            "coverage_findings": sorted(set(findings)),
            "command_count": len(journal),
            "message_count": len(messages),
            "sealed_at_unix": time.time(),
            "full_agent_rollout_claimed": complete and kind == "agent_run",
        }
        evidence["command_metrics"] = [
            {
                "command_index": ordinal,
                **{
                    key: row.get(key)
                    for key in (
                        "peak_rss_kb",
                        "timed_out",
                        "capture_limited",
                        "returncode",
                    )
                },
            }
            for ordinal, row in enumerate(journal)
            if row.get("run_id") == state["run_id"]
        ]
        # The manifest stays small; consumers stream every actual record from
        # root-owned shards. Avoid the V11 64 MiB expanded-JSON reader failure.
        from evidence import write_parts

        evidence["schema_version"] = "v15.authoring.2"
        evidence["parts"] = {
            category: write_parts(private, category, evidence.pop(category))
            for category in ("events", "outputs", "messages")
        }
        save_json(private / "authoring_evidence.json", evidence)
        execution_complete = (
            coverage["process_tree"] and coverage["tool_outputs"] and not findings
        )
        if state["delivery_mode"] in {"artifact", "workspace_state"}:
            save_json(
                private / "execution_complete.json",
                {
                    "task_id": state["task_id"],
                    "run_id": state["run_id"],
                    "complete": execution_complete,
                    "attested_by": attestation["attested_by"],
                    "episode_kind": kind,
                    "command_count": len(journal),
                },
            )
        return {
            key: evidence[key]
            for key in (
                "schema_version",
                "task_id",
                "run_id",
                "collector_complete",
                "coverage",
                "coverage_findings",
                "episode_kind",
            )
        }


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    proxy = commands.add_parser("observe")
    proxy.add_argument("--private", type=Path, default=Path("/opt/v15/state"))
    proxy.add_argument("command", nargs=argparse.REMAINDER)
    capture = commands.add_parser("record-messages")
    capture.add_argument("--private", type=Path, default=Path("/opt/v15/state"))
    capture.add_argument("--input", required=True)
    finish = commands.add_parser("seal")
    finish.add_argument("--private", type=Path, default=Path("/opt/v15/state"))
    finish.add_argument("--attestation", required=True)
    args = parser.parse_args()
    if args.action == "observe":
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        return observe(args.private, command)
    if args.action == "record-messages":
        answer = record_messages(args.private, trusted_json_input(args.input))
    else:
        answer = seal(args.private, trusted_json_input(args.attestation))
    print(json.dumps(answer, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
