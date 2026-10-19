"""Narrow startup PTY attribution; never exempts tool commands or payloads."""

import re
from runtime_replay import decode_literal

SHELL_ARGV = ["/usr/bin/bash", "--noprofile", "--norc", "--noediting", "-i"]


def terminal_startups(trace, model):
    if model.get("agent_profile") != "openhands":
        return {}
    lines, pending = [], {}
    for line in trace.splitlines():
        start = re.match(r"\s*(\d+)\s+(.*)\s+<unfinished \.\.\.>$", line)
        resume = re.match(r"\s*(\d+)\s+<\.\.\. \w+ resumed>(.*)$", line)
        if start:
            pending[start[1]] = start[1] + " " + start[2]
        elif resume and resume[1] in pending:
            lines.append(pending.pop(resume[1]) + resume[2])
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

    active, completed = {}, {}
    for ordinal, line in enumerate(lines):
        execution = re.match(
            r'\s*(\d+)\s+execve\(("(?:\\.|[^"\\])*"), \[((?:"(?:\\.|[^"\\])*"(?:, )?)*)\], .*\)\s+=\s+0(?:\s|$)',
            line,
        )
        if execution:
            pid = int(execution[1])
            active.pop(pid, None)
            argv = [
                decode_literal(x)
                for x in re.findall(r'"(?:\\.|[^"\\])*"', execution[3])
            ]
            if (
                argv == SHELL_ARGV
                and decode_literal(execution[2]) == "/usr/bin/bash"
                and group(parents.get(pid)) == model.get("pid")
            ):
                active[pid] = ordinal
        # Reads are not traced for every task. A first write (initial prompt)
        # or fork (prompt expansion) also ends the strictly pre-command window.
        boundary = re.match(
            r"\s*(\d+)\s+(?:read\(0(?:<[^>]*>)?,|(?:writev?|clone3?|fork|vfork)\()",
            line,
        )
        if boundary and int(boundary[1]) in active:
            pid = int(boundary[1])
            completed[pid] = (active.pop(pid), ordinal)
    return completed


def terminal_reason(event, startups):
    bounds = startups.get(event.get("tgid", event.get("pid")))
    if (
        bounds
        and bounds[0] < event.get("trace_index", -1) < bounds[1]
        and event.get("operation") in {"read", "write"}
        and event.get("syscall") in {"open", "openat", "openat2"}
        and event.get("executable") == "/usr/bin/bash"
        and event.get("create_or_truncate") is False
        and re.fullmatch(r"/dev/pts/[0-9]+", event.get("path", ""))
    ):
        return "registered OpenHands shell initial controlling-terminal open"
    return None
