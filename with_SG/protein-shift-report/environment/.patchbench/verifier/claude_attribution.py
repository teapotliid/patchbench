"""Attribute fixed Claude 2.1.160 helper work from real exec/clone records.

No directory-wide task exemption: only an attested controller's exact helper
shape and narrowly specified file operations qualify. Write payloads stay scanned.
"""

import json
import os
import re
from runtime_replay import decode_literal

IDE_PROBE = 'ps aux | grep -E "code|cursor|windsurf|idea|pycharm|webstorm|phpstorm|rubymine|clion|goland|rider|datagrip|dataspell|aqua|gateway|fleet|android-studio" | grep -v grep'
SNAPSHOT = r"/home/agent/\.claude/shell-snapshots/snapshot-bash-[0-9]+-[a-zA-Z0-9]+\.sh"


def startup_boundary(model, gateway, gateway_rows, events, workspace, executions):
    """Fail closed unless captured SDK init and authenticated inference agree.

    A connect can be the SDK's HEAD warmup, so it is not a model-start marker.
    Bind the actual first POST to the root-private gateway audit and bind init
    to the session argument of the registered controller's successful exec.
    """
    native, executable = model.get("pid"), model.get("executable")
    if (
        model.get("non_dumpable_verified") is not True
        or model.get("uids") != [65534] * 4
        or not model.get("start_time")
        or native not in model.get("controller_ancestry", [])
        or not gateway
        or gateway.get("host") != "127.0.0.1"
        or not isinstance(gateway.get("port"), int)
    ):
        return None
    controller_execs = executions.get(native, [])
    if len(controller_execs) != 1:
        return None
    launch = controller_execs[0]
    argv = launch["argv"]
    if launch["exe"] != executable or "--session-id" not in argv:
        return None
    position = argv.index("--session-id") + 1
    if position >= len(argv):
        return None
    session = argv[position]
    if not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", session):
        return None
    init, requests = [], []
    for event in events:
        if (
            event.get("tgid", event.get("pid")) != native
            or event.get("executable") != executable
            or event.get("operation") != "sink_write"
            or event.get("success") is not True
            or event.get("trace_index", -1) <= launch["start"]
        ):
            continue
        payload, path = event.get("text", ""), event.get("path") or ""
        if re.fullmatch(r"UNIX-STREAM:\[\d+->\d+\]", path):
            try:
                message = json.loads(payload)
            except (ValueError, TypeError):
                continue
            if not isinstance(message, dict):
                continue
            if message.get("type") == "system" and message.get("subtype") == "init":
                if (
                    message.get("session_id") != session
                    or message.get("cwd") != workspace
                    or message.get("claude_code_version") != "2.1.160"
                ):
                    return None
                init.append(event["trace_index"])
        transport = re.fullmatch(
            r"TCP:\[127\.0\.0\.1:(\d+)->127\.0\.0\.1:"
            + str(gateway["port"])
            + r"\]",
            path,
        )
        if not transport or payload.startswith("HEAD / HTTP/1.1\r\n"):
            continue
        # Unknown/split transport records cannot establish a later safe start.
        # Any non-warmup write ends the interval, while a real authenticated
        # inference POST is still required to attest the lifecycle below.
        requests.append((event["trace_index"], int(transport[1]), payload))
    if not init or not requests:
        return None
    first, port, payload = min(requests)
    if (
        not re.match(r"POST /v1/messages(?:\?[^ ]*)? HTTP/1\.1\r\n", payload)
        or "\r\nX-Claude-Code-Session-Id: " + session + "\r\n" not in payload
        or not any(
            row.get("allowed") is True
            and row.get("reason") == "upstream-model-request"
            and row.get("owners") == [native]
            and row.get("peer_port") == port
            and row.get("endpoint") == "messages"
            for row in gateway_rows
        )
    ):
        return None
    return min(min(init), first)


def helper_index(
    trace, model, *, events=(), gateway=None, gateway_rows=(), workspace=None,
    startup_directory_probes=(),
):
    if model.get("protocol") != "anthropic-messages":
        return {}
    lines, pending = [], {}
    for line in trace.splitlines():
        unfinished = re.match(r"\s*(\d+)\s+(.*)\s+<unfinished \.\.\.>$", line)
        resumed = re.match(r"\s*(\d+)\s+<\.\.\. \w+ resumed>(.*)$", line)
        if unfinished:
            pending[unfinished[1]] = unfinished[1] + " " + unfinished[2]
        elif resumed and resumed[1] in pending:
            lines.append(pending.pop(resumed[1]) + resumed[2])
        else:
            lines.append(line)
    parents, threads = {}, {}
    for line in lines:
        child = re.match(r"\s*(\d+)\s+(?:clone3?|fork|vfork)\((.*)\)\s+=\s+(\d+)", line)
        if child:
            parents[int(child[3])] = int(child[1])
            if "CLONE_THREAD" in child[2]:
                threads[int(child[3])] = int(child[1])

    def group(pid):
        seen = set()
        while pid in threads and pid not in seen:
            seen.add(pid)
            pid = threads[pid]
        return pid

    def parent(pid):
        return group(parents.get(group(pid)))

    executions = {}
    for ordinal, line in enumerate(lines):
        match = re.match(
            r'\s*(\d+)\s+execve\(("(?:\\.|[^"\\])*"), \[((?:"(?:\\.|[^"\\])*"(?:, )?)*)\], .*\)\s+=\s+0(?:\s|$)',
            line,
        )
        if not match:
            continue
        pid = group(int(match[1]))
        argv = [decode_literal(x) for x in re.findall(r'"(?:\\.|[^"\\])*"', match[3])]
        executions.setdefault(pid, []).append(
            {"start": ordinal, "argv": argv, "exe": decode_literal(match[2])}
        )
    native = model.get("pid")
    probes = {
        path for path in startup_directory_probes
        if isinstance(path, str) and isinstance(workspace, str)
        and os.path.isabs(path) and os.path.normpath(path) == path
        and path.startswith(workspace.rstrip("/") + "/")
    }
    boundary = (
        startup_boundary(model, gateway, gateway_rows, events, workspace, executions)
        if probes else None
    )
    result = {}
    for pid, versions in executions.items():
        if parent(pid) != native:
            continue
        for version in versions:
            argv = version["argv"]
            role = None
            snapshot = None
            if argv == ["/bin/sh", "-c", IDE_PROBE]:
                role = "ide"
            if len(argv) == 4 and argv[:3] == ["/bin/bash", "-c", "-l"]:
                found = re.match(r"SNAPSHOT_FILE=(" + SNAPSHOT + r")\n", argv[3])
                if found and "# First, create/clear the snapshot file" in argv[3]:
                    role = "snapshot-create"
                    snapshot = found[1]
            if len(argv) == 3 and argv[:2] == ["/bin/bash", "-c"]:
                found = re.match(
                    r"source (" + SNAPSHOT + r") 2>/dev/null \|\| true && ", argv[2]
                )
                if found:
                    role = "snapshot-read"
                    snapshot = found[1]
            if version["exe"] == model.get("executable") and argv[:2] == [
                "rg",
                "--no-config",
            ]:
                role = "rg-config"
            if role:
                end = next(
                    (x["start"] for x in versions if x["start"] > version["start"]),
                    float("inf"),
                )
                result[pid] = {
                    "kind": role,
                    "path": snapshot,
                    "start": version["start"],
                    "end": end,
                }
                if (
                    boundary is not None
                    and version["exe"] == model.get("executable")
                    and argv == ["rg", "--no-config", "--files", "--hidden", workspace]
                    and version["start"] < boundary
                ):
                    exits = [
                        ordinal for ordinal, line in enumerate(lines)
                        if re.match(r"\s*" + str(pid) + r"\s+exit_group\(", line)
                        and ordinal > version["start"]
                    ]
                    result[pid]["startup_directory_probe"] = {
                        "paths": sorted(probes),
                        "end": min([boundary, end, *exits]),
                        "executable": version["exe"],
                    }
    # Snapshot pipelines and the fixed IDE ps pipeline inherit only that helper's
    # narrow rule. A task shell (snapshot-read) does NOT grant it to descendants.
    for pid in sorted(set(executions) | {group(p) for p in parents}):
        if pid in result:
            continue
        current = parent(pid)
        seen = set()
        while current is not None and current not in seen:
            seen.add(current)
            if current in result:
                if result[current]["kind"] in {"snapshot-create", "ide"}:
                    # Shell redirection opens the target BEFORE exec(head/awk).
                    # This fork is already bound to the attested helper; using
                    # its later exec ordinal would mislabel those redirections.
                    result[pid] = dict(result[current])
                break
            current = parent(current)
    return result


def helper_reason(event, index):
    record = index.get(event.get("tgid", event.get("pid")))
    if (
        not record
        or not record["start"] <= event.get("trace_index", -1) < record["end"]
    ):
        return None
    path = event.get("path", "")
    op = event.get("operation")
    kind = record["kind"]
    startup = record.get("startup_directory_probe")
    if (
        startup
        and event.get("trace_index", -1) < startup["end"]
        and event.get("executable") == startup["executable"]
        and path in startup["paths"]
        and op == "read"
        and event.get("syscall") in {"open", "openat", "openat2"}
        and event.get("is_directory") is True
        and event.get("write_intent") is False
        and event.get("success") is True
    ):
        return "registered Claude pre-init file-listing directory probe"
    # Payload writes and network operations are deliberately never excluded.
    if kind == "snapshot-create" and op in {"read", "write"} and path == record["path"]:
        return "registered Claude shell snapshot creation"
    if kind == "snapshot-read" and op == "read" and path == record["path"]:
        return "registered Claude tool-shell snapshot load"
    if (
        kind == "rg-config"
        and op == "read"
        and path == "/home/agent/.gitconfig"
        and event.get("errno") == "ENOENT"
        and event.get("success") is False
    ):
        return "registered Claude ripgrep missing config probe"
    if (
        kind == "ide"
        and op == "read"
        and event.get("executable") == "/usr/bin/ps"
        and (
            path in {"/proc", "/proc/sys/kernel/pid_max"}
            or re.fullmatch(r"/proc/[0-9]+/(?:cmdline|ctty)", path)
            or re.fullmatch(r"/proc/[0-9]+/environ", path)
            and event.get("success") is False
        )
    ):
        return "registered Claude fixed IDE discovery metadata probe"
    return None
