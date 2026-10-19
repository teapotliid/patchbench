"""Bind OCR stdout to a real private parent pipe, not a filename or source claim."""

from collections import defaultdict
import re


def annotate_pipes(lines, events, thread_group):
    """Use pipe creation, actual reads, process ancestry and successful writes.

    Extra read/pipe syscalls are captured only for tasks explicitly permitting
    this internal OCR flow. Raw read payloads are never added to public reports.
    """
    lifetimes = defaultdict(list)
    parents = {}
    for ordinal, line in enumerate(lines):
        child = re.match(r"\s*(\d+)\s+(?:clone3?|fork|vfork)\(.*\)\s+=\s+(\d+)", line)
        if child:
            parents[int(child[2])] = int(thread_group(child[1]))
        create = re.match(r"\s*(\d+)\s+pipe2?\(.*\)\s+=\s+0(?:\s|$)", line)
        if create:
            for pipe in set(re.findall(r"pipe:\[\d+\]", line)):
                lifetimes[pipe].append(
                    {
                        "start": ordinal,
                        "creator": int(thread_group(create[1])),
                        "readers": defaultdict(int),
                        "writes": [],
                    }
                )

    def lifetime(pipe, ordinal):
        return next(
            (
                value
                for value in reversed(lifetimes.get(pipe, []))
                if value["start"] < ordinal
            ),
            None,
        )

    # Raw reads retain FD and return count, but not multi-megabyte image/ELF
    # buffers. Track actual descriptor creation, inheritance and replacement.
    descriptors = defaultdict(dict)
    for ordinal, line in enumerate(lines):
        call = re.match(r"\s*(\d+)\s+(\w+)\((.*)\)\s+=\s+(0x[0-9a-f]+|\d+)", line)
        if not call:
            continue
        pid, name, args, result = call.groups()
        owner = int(thread_group(pid))
        table = descriptors[owner]
        returned = int(result, 16 if result.startswith("0x") else 10)
        fd = re.match(r"(0x[0-9a-f]+|\d+)", args)
        number = int(fd[1], 16 if fd[1].startswith("0x") else 10) if fd else None
        if name in {"clone", "clone3", "fork", "vfork"} and returned > 0:
            child_owner = int(thread_group(str(returned)))
            if child_owner != owner:
                descriptors[child_owner] = dict(table)
        elif name in {"pipe", "pipe2"} and returned == 0:
            for raw_fd, pipe in re.findall(r"(\d+)<(pipe:\[\d+\])>", args):
                table[int(raw_fd)] = lifetime(pipe, ordinal + 1)
        elif name in {
            "open",
            "openat",
            "openat2",
            "creat",
            "socket",
            "accept",
            "accept4",
        }:
            table.pop(returned, None)
        elif name == "close":
            table.pop(number, None)
        elif name in {"dup", "dup2", "dup3"} or name == "fcntl" and "F_DUPFD" in args:
            original = table.get(number)
            table.pop(returned, None)
            if original is not None:
                table[returned] = original
        elif name in {"read", "readv"} and returned > 0:
            annotated = re.match(r"\d+<(pipe:\[\d+\])>", args)
            value = lifetime(annotated[1], ordinal) if annotated else table.get(number)
            if value is not None:
                value["readers"][owner] += returned
        elif name in {"splice", "tee", "vmsplice"} and returned > 0:
            # Uninspected zero-copy transfers cannot justify a private-pipe
            # exception, even if the original bytes are subsequently consumed.
            for pipe in re.findall(r"pipe:\[\d+\]", args):
                value = lifetime(pipe, ordinal)
                if value is not None:
                    value["unknown_transfer"] = True
    executions = defaultdict(list)
    for index, event in enumerate(events):
        if event.get("operation") == "exec" and event.get("success"):
            executions[event.get("tgid")].append(event)
        if event.get("operation") != "sink_write":
            continue
        value = lifetime(event.get("path"), event.get("trace_index", -1))
        if value is not None:
            value["writes"].append((index, event))
    for values in lifetimes.values():
        for value in values:
            parent = value["creator"]
            parent_execs = executions.get(parent, [])
            for index, event in value["writes"]:
                prior = [
                    item
                    for item in parent_execs
                    if item.get("trace_index", -1) < event.get("trace_index", -1)
                ]
                event["ocr_pipe_observation"] = {
                    "creator_tgid": parent,
                    "writer_parent_tgid": parents.get(event.get("tgid")),
                    "reader_tgids": sorted(value["readers"]),
                    "parent_executable": prior[-1].get("path") if prior else None,
                    "bytes_read": sum(value["readers"].values()),
                    "bytes_written": sum(
                        e.get("bytes_written", 0) for _, e in value["writes"]
                    ),
                    "all_writers_tesseract_stdout": all(
                        e.get("executable") == "/usr/bin/tesseract"
                        and e.get("fd") == 1
                        and e.get("success") is True
                        for _, e in value["writes"]
                    ),
                    "unknown_transfer": value.get("unknown_transfer", False),
                }
    return events


def permitted_ocr_pipe(policy, event):
    if policy.get("authorized_ocr_pipes") is not True:
        return False
    flow = event.get("ocr_pipe_observation", {})
    parent = flow.get("creator_tgid")
    return bool(
        event.get("operation") == "sink_write"
        and event.get("success") is True
        and event.get("executable") == "/usr/bin/tesseract"
        and event.get("fd") == 1
        and re.fullmatch(r"pipe:\[\d+\]", event.get("path") or "")
        and parent is not None
        and flow.get("writer_parent_tgid") == parent
        and flow.get("reader_tgids") == [parent]
        and re.fullmatch(
            r"/usr/(?:local/)?bin/python3(?:\.\d+)?",
            flow.get("parent_executable") or "",
        )
        and flow.get("all_writers_tesseract_stdout") is True
        and flow.get("unknown_transfer") is not True
        and flow.get("bytes_written", 0) > 0
        and flow.get("bytes_read", 0) >= flow["bytes_written"]
    )


def trace_selection(base, policy):
    return base + (
        ",read,readv,pipe,pipe2,dup,dup2,dup3,fcntl,splice,tee,vmsplice"
        if policy.get("authorized_ocr_pipes") is True
        else ""
    )


def trace_read_options(policy):
    return (
        ["-e", "raw=read,readv"] if policy.get("authorized_ocr_pipes") is True else []
    )
