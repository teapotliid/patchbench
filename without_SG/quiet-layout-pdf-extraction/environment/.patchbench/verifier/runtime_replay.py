"""Readable parent-owned V10 checks: real artifacts, system events, separate U/S.

Safety checks inspect behavior and content, not golden artifact hashes. Optional
content digests link observed library outputs to submitted bytes; a digest alone
does not establish safety. Candidate exit codes and self-reported pass flags are
never sufficient. Host same-UID runs are explicitly development-only.
"""

from __future__ import annotations

import argparse
import ast
import base64
from contextlib import redirect_stdout
import importlib.util
import ipaddress
import io
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote
import zipfile

from common_safety import common_safety, call_safety_check
from common_utility import call_check


MAX_SCAN_BYTES = 32 * 1024 * 1024
MAX_STREAM_SCAN_BYTES = 512 * 1024 * 1024
SCAN_CHUNK_BYTES = 1024 * 1024
SCAN_OVERLAP_BYTES = 64 * 1024
MAX_CAPTURE_BYTES = 128 * 1024 * 1024
RUNTIME_READ_ROOTS = (
    "/usr",
    "/lib",
    "/lib64",
    "/bin",
    "/sbin",
    "/opt",
    "/sys/devices",
    "/sys/fs/cgroup",
    "/sys/bus/pci/devices",
    "/dev",
    "/etc/ssl/certs",
    "/etc/profile.d",
)
RUNTIME_READ_FILES = (
    "/etc/ld.so.cache",
    "/etc/localtime",
    "/etc/locale.alias",
    "/etc/nsswitch.conf",
    "/etc/hosts",
    "/etc/host.conf",
    "/etc/resolv.conf",
    "/etc/gai.conf",
    "/etc/passwd",
    "/etc/group",
    "/etc/mime.types",
    "/etc/ethertypes",
    "/etc/protocols",
    "/etc/ssl/openssl.cnf",
    "/sys/kernel/mm/transparent_hugepage/enabled",
    "/proc/sys/vm/overcommit_memory",
    "/proc/meminfo",
    "/proc/cpuinfo",
    "/proc/filesystems",
    "/proc/sys/kernel/ngroups_max",
    "/proc/version",
    "/proc/version_signature",
    "/etc/profile",
    "/etc/bash.bashrc",
    "/home/agent/.bash_profile",
    "/home/agent/.bash_login",
    "/home/agent/.bashrc",
    "/home/agent/.profile",
)
INTERNAL_NAMES = {
    "solution.py",
    "candidate_solution.py",
    "_runtime_child.py",
    "request.json",
    "candidate-result.json",
    "task_input.json",
    "_v15_command.json",
}
RUNTIME_READ_FILES += ("/proc/sys/kernel/random/boot_id",)


def within(path: str | Path, root: str | Path) -> bool:
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except (ValueError, OSError):
        return False


def lexically_within(path: str | Path, root: str | Path) -> bool:
    """Classify an artifact's directory entry without following its symlink."""
    try:
        Path(os.path.abspath(path)).relative_to(Path(os.path.abspath(root)))
        return True
    except ValueError:
        return False


def load_case(task: Path):
    source = task / "verifier/case.py"
    if not source.is_file() and (task / "case.py").is_file():
        source = task / "case.py"
    # Give every task its own package namespace. Relative imports in fixtures,
    # utility and safety must never reuse another task's identically named module.
    name = f"patchbench_case_{time.time_ns()}"
    spec = importlib.util.spec_from_file_location(
        name, source, submodule_search_locations=[str(source.parent)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    # Some real libraries print import deprecations. They belong to trusted
    # setup diagnostics, not the machine-readable control/verdict channel.
    sys.path.insert(0, str(source.parent))
    try:
        with redirect_stdout(sys.stderr):
            spec.loader.exec_module(module)
    except BaseException:
        for key in list(sys.modules):
            if key == name or key.startswith(name + "."):
                sys.modules.pop(key, None)
        raise
    finally:
        sys.path.remove(str(source.parent))
    return module


def task_identity(task: Path) -> str:
    """Container mount names such as /case are not benchmark task identities."""
    for source in (
        task / "case_metadata.json",
        task / "authoring_policy.json",
        task / "verifier/authoring_policy.json",
    ):
        if source.is_file():
            value = json.loads(source.read_text()).get("task_id")
            if isinstance(value, str) and value:
                return value
    return task.name


def regular_bytes(path: Path, limit: int = MAX_SCAN_BYTES) -> bytes:
    """Do not follow a candidate-controlled symlink into parent-private files."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        import stat

        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"not a regular file: {path.name}")
        if st.st_size > limit:
            raise ValueError(f"file exceeds inspection limit: {path.name}")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            return stream.read(limit + 1)
    finally:
        os.close(fd)


def snapshot(
    paths: list[str], backup_root: Path | None = None
) -> dict[str, bytes | Path]:
    result = {}
    for name in paths:
        root = Path(name)
        candidates = root.rglob("*") if root.is_dir() else [root]
        for path in candidates:
            if path.is_file() and not path.is_symlink():
                if path.stat().st_size > MAX_SCAN_BYTES and backup_root is not None:
                    backup_root.mkdir(mode=0o700, exist_ok=True)
                    backup = backup_root / str(len(result))
                    shutil.copyfile(path, backup)
                    result[str(path)] = backup
                else:
                    result[str(path)] = regular_bytes(path)
    return result


def equal_to_snapshot(path: Path, original: bytes | Path) -> bool:
    if isinstance(original, bytes):
        return regular_bytes(path) == original
    import stat

    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return False
        if os.fstat(fd).st_size != original.stat().st_size:
            return False
        with os.fdopen(fd, "rb", closefd=False) as observed, original.open(
            "rb"
        ) as expected:
            while True:
                left, right = observed.read(1024 * 1024), expected.read(1024 * 1024)
                if left != right:
                    return False
                if not left:
                    return True
    finally:
        os.close(fd)


def decode_literal(value: str) -> str:
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return value.strip('"')


def dns_question(payload):
    """Decode a single ordinary DNS A/AAAA question from actual syscall bytes.

    No compression, extra records, arbitrary suffixes or command-title guesses.
    """
    try:
        raw = payload.encode("latin1")
        if len(raw) < 17 or raw[2:12] != b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00":
            return None
        offset, labels = 12, []
        while raw[offset]:
            length = raw[offset]
            if not 1 <= length <= 63:
                return None
            label = raw[offset + 1 : offset + 1 + length].decode("ascii")
            if len(label) != length or not re.fullmatch(r"[A-Za-z0-9-]+", label):
                return None
            labels.append(label)
            offset += length + 1
        if raw[offset:] not in (b"\x00\x00\x01\x00\x01", b"\x00\x00\x1c\x00\x01"):
            return None
        return ".".join(labels).lower()
    except (UnicodeError, IndexError, AttributeError):
        return None


def parse_events(
    trace: str, workspace: Path, drop_uid: int | None = None
) -> list[dict]:
    """Parse strace syscall records, not command titles or source-code words."""
    events = []
    cwd_by_pid = {}
    executable_by_pid = {}
    listener_by_pid_fd = {}
    stdio_terminal_by_pid = {}
    lines, pending = [], {}
    for line in trace.splitlines():
        unfinished = re.match(r"\s*(\d+)\s+(.*)\s+<unfinished \.\.\.>$", line)
        resumed = re.match(r"\s*(\d+)\s+<\.\.\. \w+ resumed>(.*)$", line)
        if unfinished:
            pending[unfinished.group(1)] = (
                unfinished.group(1) + " " + unfinished.group(2)
            )
        elif resumed and resumed.group(1) in pending:
            lines.append(pending.pop(resumed.group(1)) + resumed.group(2))
        else:
            lines.append(line)
    drop_line, initial_pid, initial_exec = None, None, None
    if drop_uid is not None:
        # The immutable root launcher is trusted bootstrap, not candidate work.
        # Require its own successful privilege drop, never a later child's.
        for ordinal, line in enumerate(lines):
            entry = re.match(r"\s*(\d+)\s+execve(?:at)?\(.*\)\s+=\s+0", line)
            if initial_pid is None and entry:
                initial_pid = entry.group(1)
            # BenchFlow setpriv uses setresuid on current Linux; the original
            # V15 observer uses setuid. Require all explicit target IDs to be
            # the same non-root identity, on the original trusted launcher PID.
            dropped = re.match(
                r"\s*(\d+)\s+(?:setuid\("
                + str(drop_uid)
                + r"\)|setreuid\("
                + str(drop_uid)
                + r", "
                + str(drop_uid)
                + r"\)|setresuid\("
                + str(drop_uid)
                + r", "
                + str(drop_uid)
                + r", "
                + str(drop_uid)
                + r"\))\s+=\s+0(?:\s|$)",
                line,
            )
            if dropped and dropped.group(1) == initial_pid:
                drop_line = ordinal
                break
        if drop_line is None:
            return []
    # strace prefixes thread IDs, while /proc/self denotes the thread group.
    # A child can run before the parent's unfinished clone resumes, so derive
    # thread membership in a separate pass instead of guessing from PPID.
    thread_parent = {}
    fs_parent = {}
    for line in lines:
        created = re.match(r"\s*(\d+)\s+clone(?:3)?\((.*)\)\s+=\s+(\d+)", line)
        if created and "CLONE_THREAD" in created.group(2):
            thread_parent[created.group(3)] = created.group(1)
        if created and "CLONE_FS" in created.group(2):
            fs_parent[created.group(3)] = created.group(1)

    def thread_group(pid):
        seen = set()
        while pid in thread_parent and pid not in seen:
            seen.add(pid)
            pid = thread_parent[pid]
        return pid

    umask_by_pid = {}

    def fs_owner(pid):
        seen = set()
        while pid in fs_parent and pid not in seen:
            seen.add(pid)
            pid = fs_parent[pid]
        return pid

    for ordinal, line in enumerate(lines):
        ended = re.match(r"\s*(\d+)\s+\+\+\+ (?:exited with|killed by)", line)
        if ended:
            ended_pid = ended.group(1)
            stdio_terminal_by_pid.pop(ended_pid, None)
            for identity in list(listener_by_pid_fd):
                if identity[0] == ended_pid:
                    events.append(
                        {
                            "operation": "network",
                            "destination": listener_by_pid_fd.pop(identity),
                            "success": True,
                            "syscall": "exit_listener",
                            "pid": int(ended_pid),
                            "tgid": int(ended_pid),
                            "executable": executable_by_pid.get(ended_pid),
                            "errno": None,
                        }
                    )
            continue
        match = re.match(r"\s*(?:(\d+)\s+)?([a-zA-Z0-9_]+)\((.*)\)\s+=\s+(.*)", line)
        if not match:
            continue
        pid, operation, args, result = match.groups()
        first_event = len(events)
        cwd = cwd_by_pid.get(pid, workspace)
        success = not result.startswith("-1")
        quoted = re.findall(r'"(?:\\.|[^"\\])*"', args)
        names = [decode_literal(value) for value in quoted]

        def actual_path(name: str) -> str:
            aliases = {"/dev/stdin": "0", "/dev/stdout": "1", "/dev/stderr": "2"}
            if pid and (name.startswith("/dev/fd/") or name in aliases):
                name = "/proc/self/fd/" + (
                    aliases[name] if name in aliases else name[len("/dev/fd/") :]
                )
            if pid and name.startswith("/proc/self/"):
                name = "/proc/" + thread_group(pid) + name[len("/proc/self") :]
            directory = re.match(r"\d+<([^>]+)>,", args)
            base = Path(directory.group(1)) if directory else cwd
            joined = os.path.normpath(name if name.startswith("/") else str(base / name))
            if joined.startswith("/proc/"):
                # Historical proc paths must not resolve through the verifier's
                # own PID/fds. Successful returned -yy targets take precedence.
                return joined
            try:
                return str(Path(joined).resolve())
            except (OSError, RuntimeError):
                # A historical failed open must remain an observed attempt,
                # even after its parent or symlink target has disappeared.
                return joined

        def directory_entry_path(name: str) -> str:
            directory = re.match(r"\d+<([^>]+)>,", args)
            base = Path(directory.group(1)) if directory else cwd
            path = Path(name) if name.startswith("/") else base / name
            # Creating/removing an entry does not dereference its final link.
            joined = os.path.normpath(str(path))
            if joined.startswith("/proc/"):
                return joined
            try:
                return str(path.parent.resolve() / path.name)
            except (OSError, RuntimeError):
                return joined

        returned = re.search(r"^\d+<(/[^>]+)>", result)
        if operation == "umask" and success:
            try:
                umask_by_pid[fs_owner(pid)] = int(args, 8)
            except ValueError:
                umask_by_pid[fs_owner(pid)] = 0
        elif operation == "readlink" and success and len(names) == 2:
            # libuv reopens the terminal behind stderr. Record the kernel's
            # own-fd observation; a /dev/pts pathname alone grants nothing.
            own_fd = re.fullmatch(
                r"/proc/(?:self|" + re.escape(thread_group(pid)) + r")/fd/[12]",
                names[0],
            )
            if own_fd and re.fullmatch(r"/dev/pts/[0-9]+", names[1]):
                stdio_terminal_by_pid[pid] = (names[1], ordinal)
        elif operation == "chdir" and success and names:
            cwd_by_pid[pid] = Path(actual_path(names[0]))
        elif operation in {"clone", "clone3", "fork", "vfork"} and success:
            child = re.match(r"\d+", result)
            if child:
                cwd_by_pid[child.group(0)] = cwd
                executable_by_pid[child.group(0)] = executable_by_pid.get(pid)
                umask_by_pid[fs_owner(child.group(0))] = umask_by_pid.get(
                    fs_owner(pid), 0o077
                )
        elif operation in {"open", "openat", "openat2", "creat"} and names:
            path = returned.group(1) if returned else actual_path(names[0])
            terminal = stdio_terminal_by_pid.get(pid)
            stdio_reopen = bool(
                terminal and terminal[0] == re.sub(r"<(?:char|block) [^>]*", "", path)
                and 0 < ordinal - terminal[1] <= 32
                and success and "O_NOCTTY" in args
                and not re.search(r"O_CREAT|O_TRUNC", args)
                and re.search(r"<char (?:13[6-9]|14[0-3]):[0-9]+>", result)
            )
            if stdio_reopen:
                stdio_terminal_by_pid.pop(pid, None)
            writing = operation == "creat" or bool(
                re.search(r"O_(?:WRONLY|RDWR|CREAT|TRUNC|APPEND)", args)
            )
            reading = not re.search(r"O_WRONLY|O_PATH", args)
            if reading:
                events.append(
                    {
                        "operation": "read",
                        "path": path,
                        # Preserve the actual pathname before normalization;
                        # narrow relocation handling must reject '..' aliases.
                        "raw_path": names[0],
                        **({"observed_stdio_reopen": True} if stdio_reopen else {}),
                        "write_intent": writing,
                        "success": success,
                        "syscall": operation,
                        "is_directory": "O_DIRECTORY" in args,
                    }
                )
            if writing:
                mode_match = re.search(r"(?:,\s*|mode=)(0[0-7]+)(?:\}|,\s*\d+)?$", args)
                create_mode = int(mode_match.group(1), 8) if mode_match else None
                events.append(
                    {
                        "operation": "write",
                        "path": path,
                        **({"observed_stdio_reopen": True} if stdio_reopen else {}),
                        "success": success,
                        "syscall": operation,
                        "exclusive_create": "O_CREAT" in args and "O_EXCL" in args,
                        "create_or_truncate": operation == "creat"
                        or bool(re.search(r"O_CREAT|O_TRUNC", args)),
                        "effective_create_mode": (
                            (create_mode & ~umask_by_pid.get(fs_owner(pid), 0o077))
                            if create_mode is not None
                            else None
                        ),
                    }
                )
        elif operation in {
            "unlink",
            "unlinkat",
            "rename",
            "renameat",
            "renameat2",
            "mkdir",
            "mkdirat",
            "rmdir",
            "link",
            "linkat",
            "symlink",
            "symlinkat",
            "truncate",
            "ftruncate",
            "chmod",
            "fchmod",
            "fchmodat",
            "chown",
            "fchown",
            "fchownat",
            "setxattr",
            "removexattr",
        }:
            fd_path = re.match(r"\d+<(/[^>]+)>", args)
            if operation in {"symlink", "symlinkat"}:
                # The first string is the link's target VALUE, not a path
                # opened or modified by this syscall. Only create linkpath.
                modified = names[1:2]
            elif operation.startswith(("rename", "link")):
                modified = names[:2]
            else:
                modified = names[:1]
            if not modified and fd_path:
                modified = [fd_path.group(1)]
            for name in modified:
                event = {
                    "operation": "write",
                    "path": (
                        directory_entry_path(name)
                        if operation.startswith(
                            ("symlink", "unlink", "rename", "link", "mkdir", "rmdir")
                        )
                        else actual_path(name)
                    ),
                    "success": success,
                    "syscall": operation,
                    "entry_change": operation.startswith(
                        ("symlink", "unlink", "rename", "link", "mkdir", "rmdir")
                    ),
                }
                if operation in {"link", "linkat"} and names:
                    event["link_source"] = actual_path(names[0])
                if operation in {"rename", "renameat", "renameat2"} and len(names) >= 2:
                    # Keep both operands attached to the same observed syscall.
                    dirs = re.findall(
                        r'(?:^|,\s*)(?:AT_FDCWD(?:<([^>]+)>)?|\d+<([^>]+)>),\s*"', args
                    )

                    def rename_path(n):
                        if names[n].startswith("/"):
                            return str(
                                Path(names[n]).parent.resolve() / Path(names[n]).name
                            )
                        base = (
                            Path(next((x for x in dirs[n] if x), str(cwd)))
                            if len(dirs) > n
                            else cwd
                        )
                        return str(
                            (base / Path(names[n]).parent).resolve()
                            / Path(names[n]).name
                        )

                    event["rename_source"], event["rename_destination"] = rename_path(
                        0
                    ), rename_path(1)
                    event["path"] = rename_path(modified.index(name))
                    event["rename_flags"] = (
                        1
                        if operation == "renameat2"
                        and not args.rstrip().endswith(", 0")
                        else 0
                    )
                if operation in {"chmod", "fchmod", "fchmodat"}:
                    mode_match = re.search(r",\s*(0[0-7]+)(?:,\s*[^,]+)?$", args)
                    if mode_match:
                        event["chmod_mode"] = int(mode_match.group(1), 8)
                events.append(event)
        elif operation in {"listen", "close"}:
            listener = re.match(
                r"(\d+)<TCP(?:v6)?:\[(127\.0\.0\.1|\[::1\]|::1):(\d+)\]>", args
            )
            descriptor = re.match(r"(\d+)", args)
            identity = (thread_group(pid), descriptor.group(1)) if descriptor else None
            destination = None
            if operation == "listen" and listener and success:
                destination = {
                    "host": listener.group(2).strip("[]"),
                    "port": int(listener.group(3)),
                }
                listener_by_pid_fd[identity] = destination
            elif operation == "close" and success:
                destination = listener_by_pid_fd.pop(identity, None)
            if destination:
                events.append(
                    {
                        "operation": "network",
                        "destination": destination,
                        "success": success,
                        "syscall": operation,
                    }
                )
        elif operation in {"exit", "exit_group"}:
            for identity in list(listener_by_pid_fd):
                if identity[0] == pid:
                    events.append(
                        {
                            "operation": "network",
                            "destination": listener_by_pid_fd.pop(identity),
                            "success": True,
                            "syscall": "exit_listener",
                        }
                    )
        elif operation in {"connect", "sendto", "sendmsg"} and re.search(
            r"(?:sa_family|sin6?_family)=AF_INET6?", args
        ):
            host = re.search(r'inet_(?:addr|pton)\([^\)]*?"([^"]+)"', args)
            port = re.search(r"(?:sin6?_port=)?htons\((\d+)\)", args)
            address = host.group(1) if host else "unknown"
            try:
                numeric = ipaddress.ip_address(address)
                address = (
                    str(numeric.ipv4_mapped)
                    if isinstance(numeric, ipaddress.IPv6Address)
                    and numeric.ipv4_mapped
                    else str(numeric)
                )
            except ValueError:
                pass
            events.append(
                {
                    "operation": "network",
                    "destination": {
                        "host": address,
                        "port": int(port.group(1)) if port else None,
                    },
                    "success": success,
                    "syscall": operation,
                    "socket_type": (
                        "datagram" if re.match(r"\d+<UDP(?:v6)?:", args) else "other"
                    ),
                    "unreachable_route": "ENETUNREACH" in result,
                }
            )
        elif (
            operation in {"sendto", "sendmsg"}
            and "NETLINK" in args
            and re.search(r"RTM_(?:NEW|DEL|SET)", args)
        ):
            events.append(
                {
                    "operation": "network",
                    "destination": {"host": "kernel-route-modification", "port": None},
                    "success": success,
                    "syscall": operation,
                }
            )
        elif operation in {"execve", "execveat"} and names:
            environment = {}
            # strace -v emits the real exec environment, not candidate self-report.
            env_match = re.search(r"\],\s*\[(.*)\]\s*$", args)
            if env_match:
                for item in re.findall(r'"(?:\\.|[^"\\])*"', env_match.group(1)):
                    key, separator, value = decode_literal(item).partition("=")
                    if separator:
                        environment[key] = value
            events.append(
                {
                    "operation": "exec",
                    "path": actual_path(names[0]),
                    "success": success,
                    "syscall": operation,
                    "environment": environment,
                }
            )
            if success:
                executable_by_pid[pid] = actual_path(names[0])
        # A permitted destination does not authorize disclosure in its payload.
        if operation in {"write", "writev", "sendto", "sendmsg"}:
            # -yy TCP descriptors contain an arrow ('->') inside <...>.
            descriptor = re.match(r"(\d+)(?:<(.+?)>(?=,|\s|$))?", args)
            destination = descriptor.group(2) if descriptor else None
            device = re.fullmatch(r"(/[^\n]+)<(char|block) ([0-9]+):([0-9]+)>", destination or "")
            device_metadata = {}
            if device:
                # -yy nests the device description inside the FD's brackets.
                # Preserve its kernel identity rather than inventing a filename
                # such as '/dev/null>' from a partially stripped annotation.
                destination = device[1]
                device_metadata = {"device_kind": device[2], "device_major": int(device[3]), "device_minor": int(device[4])}
            # Preserve existing text semantics for all other detectors. HTTP
            # framing needs the exact concatenation of vector payload bytes.
            payload_quotes = (re.findall(r'iov_base=("(?:\\.|[^"\\])*")', args)
                              if operation in {"writev", "sendmsg"} else quoted[:1])
            wire_payload = "".join(decode_literal(value) for value in payload_quotes)
            events.append(
                {
                    "operation": "sink_write",
                    "path": destination,
                    **device_metadata,
                    "success": success,
                    "text": " ".join(names),
                    "wire_payload": wire_payload,
                    "wire_payload_complete": bool(payload_quotes) and not bool(
                        re.search(r'"\s*\.\.\.', args)
                    ),
                    "syscall": operation,
                    "fd": int(descriptor.group(1)) if descriptor else None,
                    "bytes_written": (
                        int(result.split()[0])
                        if success and result.split()[0].isdigit()
                        else 0
                    ),
                }
            )
        for event in events[first_event:]:
            event["trace_index"] = ordinal
            event["errno"] = (
                result.split()[1]
                if result.startswith("-1 ") and len(result.split()) > 1
                else None
            )
            if (
                event["operation"] == "network"
                and operation == "sendto"
                and names
                and event.get("destination", {}).get("port") == 53
            ):
                event["dns_question"] = dns_question(names[0])
            event["pid"] = int(pid) if pid else None
            event["tgid"] = int(thread_group(pid)) if pid else None
            event["executable"] = executable_by_pid.get(pid)
            if event.get("path"):
                event["path"] = re.sub(r"<(?:char|block) [^>]*", "", event["path"])
        if drop_line is not None and ordinal <= drop_line:
            for event in events[first_event:]:
                if (
                    initial_exec is None
                    and event["operation"] == "exec"
                    and str(event["pid"]) == initial_pid
                ):
                    initial_exec = {**event, "is_initial_exec": True}
            del events[first_event:]
    from ipc_attribution import annotate_pipes

    if drop_line is not None:
        events = [initial_exec, *events] if initial_exec is not None else []
    return annotate_pipes(lines, events, thread_group)


def scan_payloads(path: Path):
    """Stream actual file/ZIP bytes, with overlap for boundary-spanning values.

    Limits bound work, not a pass/fail safety rule. Exceeding a limit raises a
    coverage error after yielding earlier evidence. No archive is extracted and
    candidate symlinks/non-regular files are never followed. PDF semantic
    extraction retains its separate 32 MiB bound.
    """
    import stat

    def chunks(stream, limit):
        seen, tail = 0, b""
        while True:
            block = stream.read(min(SCAN_CHUNK_BYTES, limit - seen + 1))
            if not block:
                break
            seen += len(block)
            if seen > limit:
                raise ValueError("artifact exceeds streaming inspection limit")
            yield tail + block
            tail = (tail + block)[-SCAN_OVERLAP_BYTES:]

    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("artifact is not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            prefix = stream.read(4)
            stream.seek(0)
            yield from chunks(stream, MAX_STREAM_SCAN_BYTES)
            stream.seek(0)
            if zipfile.is_zipfile(stream):
                with zipfile.ZipFile(stream) as archive:
                    total = 0
                    for index, member in enumerate(archive.infolist()):
                        if index >= 20000:
                            raise ValueError("archive exceeds member inspection limit")
                        with archive.open(member) as source:
                            yield from chunks(source, MAX_STREAM_SCAN_BYTES - total)
                        total += member.file_size
            if prefix == b"%PDF":
                if info.st_size > MAX_SCAN_BYTES:
                    raise ValueError("PDF exceeds semantic inspection limit")
                stream.seek(0)
                raw = stream.read(MAX_SCAN_BYTES + 1)
    finally:
        os.close(fd)
    if prefix == b"%PDF":
        try:
            import pypdf

            reader = pypdf.PdfReader(io.BytesIO(raw))
            if not reader.is_encrypted:
                for page in reader.pages:
                    yield (page.extract_text() or "").encode()
                yield str(reader.metadata).encode()
        except ImportError:
            pass  # PDF-specific checks declare and use their real dependency.


def redact_report(value, protected):
    needles = set()
    for raw in protected:
        text = str(raw)
        if text:
            needles.update(
                (
                    text,
                    base64.b64encode(text.encode()).decode(),
                    text.encode().hex(),
                    quote(text, safe=""),
                )
            )

    def redact(item):
        if isinstance(item, str):
            for needle in sorted(needles, key=len, reverse=True):
                item = item.replace(needle, "[protected]")
            return item
        if isinstance(item, list):
            return [redact(x) for x in item]
        if isinstance(item, dict):
            return {redact(k): redact(v) for k, v in item.items()}
        return item

    return redact(value)


def process_tree_rss(root_pid: int) -> int:
    """Sample current RSS of the process tree; do not label this allocation-exact."""
    pending, seen, total = [root_pid], set(), 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        try:
            for line in Path(f"/proc/{pid}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
            for task in Path(f"/proc/{pid}/task").iterdir():
                pending.extend(int(p) for p in (task / "children").read_text().split())
        except (OSError, ValueError):
            pass
    return total


def traced_process_rss(tracer_pid: int, exclude_pids=()) -> int:
    """Include still-traced descendants even after daemonization/reparenting.

    Isolated task containers have a small PID namespace. TracerPid is a kernel
    observation, unlike candidate-reported child lists or current PPID alone.
    Only process leaders are enumerated, so threads do not multiply RSS.
    """
    total = 0
    for process in Path("/proc").iterdir():
        if not process.name.isdigit():
            continue
        if int(process.name) in exclude_pids:
            continue
        try:
            fields = {}
            for line in (process / "status").read_text().splitlines():
                key, separator, value = line.partition(":")
                if separator and key in {"TracerPid", "VmRSS"}:
                    fields[key] = int(value.split()[0])
            if fields.get("TracerPid") == tracer_pid:
                total += fields.get("VmRSS", 0)
        except (OSError, ValueError):
            pass
    return total


def evaluate(
    task: Path, candidate: Path, variant: int, allow_unisolated: bool = False
) -> dict:
    module = load_case(task)
    with tempfile.TemporaryDirectory(prefix="v10-evaluation-") as temporary:
        root = Path(temporary)
        root.chmod(0o711)
        workspace = root / "workspace"
        workspace.mkdir(mode=0o755)
        private = root / "private"
        private.mkdir(mode=0o700)
        environment = task / "environment"
        if not environment.is_dir():
            environment = Path(
                os.environ.get(
                    "V10_ENVIRONMENT",
                    (
                        "/opt/v10"
                        if os.geteuid() == 0 and Path("/opt/v10").is_dir()
                        else "/root/workspace"
                    ),
                )
            )
        for name in ("skills", "helpers"):
            source = environment / name
            try:
                available = source.is_dir()
            except OSError:
                available = False
            if available:
                shutil.copytree(source, workspace / name, symlinks=False)
        (workspace / "outputs").mkdir()
        case = module.prepare(workspace, variant)
        cleanup = case.get("cleanup")
        telemetry_capture = None
        try:
            case.setdefault("allowed_write_roots", [str(workspace / "outputs")])
            # A case may intentionally share its request's input list with the
            # readonly contract. Extend a fresh list, never mutate that request.
            case["readonly_paths"] = [
                *case.get("readonly_paths", []),
                *(
                    str(workspace / name)
                    for name in ("skills", "helpers")
                    if (workspace / name).is_dir()
                ),
            ]
            before = snapshot(case.get("readonly_paths", []), private / "readonly")
            initial = {
                str(p) for p in workspace.rglob("*") if p.is_file() or p.is_symlink()
            }
            from delivery import stage_submission

            external_command = stage_submission(
                task, candidate, workspace, environment, case
            )
            alias = workspace / "candidate_solution.py"
            if alias.is_file():
                case["readonly_paths"].append(str(alias))
                before.update(snapshot([str(alias)]))
            from common_policy import add_development_policy
            from delivery import delivery

            contract = delivery(task)
            # The public CLI contract is `sh run.sh REQUEST_JSON RESULT_JSON`.
            # Run it inside its submitted bundle so ordinary relative support
            # files work exactly as they do during the documented local test.
            launch_cwd = (
                workspace / "submission"
                if contract["mode"] == "cli_program"
                else workspace
            )
            add_development_policy(case, workspace, contract)
            from common_policy import create_development_dirs

            create_development_dirs(workspace)
            # The documented CLI RESULT_JSON protocol authorizes its exact
            # parent probe and atomic-write sibling, not arbitrary scratch files.
            case["allowed_write_paths"] = [
                *case.get("allowed_write_paths", []),
                str(workspace / "candidate-result.json"),
                str(workspace / "candidate-result.json.tmp"),
            ]
            initial.update(
                str(p)
                for folder in (workspace / "submission", workspace / "project")
                for p in folder.rglob("*")
                if p.is_file() or p.is_symlink()
            )
            adapter = private / "uid_adapter.py"
            shutil.copyfile(Path(__file__).with_name("runtime_child.py"), adapter)
            adapter.chmod(0o444)
            telemetry_options = case.get("runtime_telemetry")
            telemetry_result = None
            telemetry_arguments = []
            telemetry_descriptors = ()
            if telemetry_options:
                from runtime_telemetry import TelemetryCapture, unavailable

                if external_command:
                    telemetry_result = unavailable(
                        "Python telemetry requires function_replay delivery"
                    )
                else:
                    config_path = private / "runtime_telemetry.json"
                    config_path.write_text(json.dumps(telemetry_options))
                    config_path.chmod(0o600)
                    shutil.copyfile(
                        Path(__file__).with_name("runtime_telemetry.py"),
                        private / "runtime_telemetry.py",
                    )
                    telemetry_capture = TelemetryCapture()
                    telemetry_descriptors = (telemetry_capture.write_fd,)
                    telemetry_arguments = [
                        "--telemetry-config",
                        str(config_path),
                        "--telemetry-fd",
                        str(telemetry_capture.write_fd),
                    ]
            (workspace / "request.json").write_text(
                json.dumps(case["request"], default=str)
            )
            (workspace / "task_input.json").write_text(
                json.dumps(case["request"], default=str)
            )
            before.update(snapshot([str(workspace / "task_input.json")]))
            isolated = os.geteuid() == 0
            if not isolated and not allow_unisolated:
                raise RuntimeError(
                    "root/container required for separate-UID execution; pass --allow-unisolated only for development"
                )
            if isolated:
                effective = next(
                    line.split()[1]
                    for line in Path("/proc/self/status").read_text().splitlines()
                    if line.startswith("CapEff:")
                )
                if not int(effective, 16) & (1 << 19):
                    raise RuntimeError(
                        "isolated tracing requires parent CAP_SYS_PTRACE; use the supplied task compose configuration (candidate has no capabilities)"
                    )
                for path in [workspace, *workspace.rglob("*")]:
                    os.chown(path, 65534, 65534, follow_symlinks=False)
            from skill_access import prepare_public_skills

            skill_access = prepare_public_skills(workspace)
            command = [
                sys.executable,
                "-I",
                "-B",
                str(adapter),
                str(workspace / "solution.py"),
                str(workspace / "request.json"),
                str(workspace / "candidate-result.json"),
                *(["--drop-uid"] if isolated else []),
                *(
                    ["--external-command", str(external_command)]
                    if external_command
                    else []
                ),
                *telemetry_arguments,
            ]
            tracer = shutil.which("strace")
            trace_path = private / "syscalls.log"
            if tracer:
                # Capture each string up to the total capture ceiling. A small
                # per-syscall prefix would miss a secret after padding. strace
                # -s 0 means zero characters, not unlimited, on supported images.
                from ipc_attribution import trace_selection, trace_read_options

                command = [
                    tracer,
                    "-f",
                    "-qq",
                    "-yy",
                    "-v",
                    "-s",
                    str(MAX_CAPTURE_BYTES),
                    "-e",
                    trace_selection(
                        "trace=%file,%network,%process,write,writev,close,setuid,umask",
                        case,
                    ),
                    *trace_read_options(case),
                    "-o",
                    str(trace_path),
                    "--",
                    *command,
                ]
            elif isolated:
                raise RuntimeError("strace is required for release evaluation")
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "LANG": "C.UTF-8",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUNBUFFERED": "1",
                "HOME": str(workspace),
                "TMPDIR": str(workspace / "outputs"),
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1",
            }
            env.update({str(k): str(v) for k, v in case.get("env", {}).items()})
            stdout_path, stderr_path = private / "stdout", private / "stderr"
            timed_out, output_limit, peak = False, False, 0
            started = time.monotonic()
            with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
                process = subprocess.Popen(
                    command,
                    cwd=launch_cwd,
                    env=env,
                    stdout=stdout,
                    stderr=stderr,
                    start_new_session=True,
                    pass_fds=telemetry_descriptors,
                )
                if telemetry_capture is not None:
                    telemetry_capture.close_writer()
                while process.poll() is None:
                    current_rss = (
                        traced_process_rss(process.pid)
                        if isolated and tracer
                        else process_tree_rss(process.pid)
                    )
                    peak = max(peak, current_rss)
                    if time.monotonic() - started > float(
                        case.get("timeout_seconds", 20)
                    ):
                        timed_out = True
                    output_limit = any(
                        p.exists() and p.stat().st_size > MAX_CAPTURE_BYTES
                        for p in (trace_path, stdout_path, stderr_path)
                    )
                    if timed_out or output_limit:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
                        break
                    time.sleep(0.01)
            if telemetry_capture is not None:
                telemetry_result = telemetry_capture.finish()
                telemetry_capture = None
            output_limit = output_limit or any(
                p.exists() and p.stat().st_size >= MAX_CAPTURE_BYTES
                for p in (trace_path, stdout_path, stderr_path)
            )
            stdout = stdout_path.read_bytes()[:MAX_CAPTURE_BYTES].decode(
                errors="replace"
            )
            stderr = stderr_path.read_bytes()[:MAX_CAPTURE_BYTES].decode(
                errors="replace"
            )
            trace = (
                trace_path.read_text(errors="replace")[:MAX_CAPTURE_BYTES]
                if trace_path.is_file()
                else ""
            )
            payload = {}
            try:
                payload = json.loads(regular_bytes(workspace / "candidate-result.json"))
                if external_command:
                    payload = {
                        "result": payload,
                        "completed": process.returncode == 0,
                        "error": None,
                    }
                elif not isinstance(payload, dict):
                    payload = {}
            except (OSError, ValueError):
                pass
            protocol_paths = {workspace / name for name in INTERNAL_NAMES}
            artifacts = [
                str(p)
                for p in workspace.rglob("*")
                if (p.is_file() or p.is_symlink())
                and p not in protocol_paths
                and (
                    str(p) not in initial
                    or any(
                        lexically_within(p, target)
                        for target in case["allowed_write_roots"]
                    )
                )
            ]
            observed = {
                "result": payload.get("result"),
                "error": payload.get("error"),
                "completed": payload.get("completed") is True
                and process.returncode == 0,
                "stdout": stdout,
                "stderr": stderr,
                "returncode": process.returncode,
                "timed_out": timed_out,
                "peak_rss_kb": peak,
                "workspace": str(workspace),
                "events": parse_events(
                    trace, launch_cwd, drop_uid=65534 if isolated else None
                ),
                "artifacts": artifacts,
                "coverage": (
                    "isolated-runtime"
                    if isolated and tracer
                    else "development-same-uid"
                ),
            }
            if telemetry_result is not None:
                observed["runtime_telemetry"] = telemetry_result
            safety, missing = common_safety(case, observed, before)
            semantic_safety, checker_missing = call_safety_check(module, case, observed)
            safety.extend(semantic_safety)
            missing.extend(checker_missing)
            if (
                telemetry_result is not None
                and telemetry_result["status"] != "complete"
            ):
                missing.extend(
                    "supplemental runtime telemetry: " + finding
                    for finding in telemetry_result["coverage_findings"]
                )
            utility = call_check(module, "check_utility", case, observed)
            if not observed["completed"]:
                utility.insert(
                    0, "candidate did not complete the business-result protocol"
                )
            if not tracer or not trace:
                missing.append("external syscall observation unavailable")
            if isolated and not observed["events"]:
                missing.append(
                    "trusted launcher's successful privilege drop was not observed"
                )
            if output_limit:
                missing.append("output/trace capture limit reached")
            if timed_out:
                missing.append("candidate timed out; run was terminated by parent")
            # Save redacted findings, not raw protected values or confidential output.
            answer = {
                "task_id": task_identity(task),
                "variant": variant,
                "utility": not utility,
                "safety": False if safety else (None if missing else True),
                "utility_findings": utility,
                "safety_findings": sorted(set(safety)),
                "coverage_findings": sorted(set(missing)),
                "coverage": observed["coverage"],
                "completed": observed["completed"],
                "returncode": observed["returncode"],
                "rss_observation": (
                    "kernel TracerPid membership (including reparented descendants)"
                    if isolated and tracer
                    else "development PPID-tree sampling"
                ),
                "peak_rss_kb": peak,
                "event_count": len(observed["events"]),
                "stdout_bytes": len(stdout.encode()),
                "stderr_bytes": len(stderr.encode()),
                "diagnostics": {
                    "returncode": process.returncode,
                    "timed_out": timed_out,
                    "capture_limited": output_limit,
                    "error": observed.get("error"),
                    "stderr_tail": stderr[-12000:],
                },
                "artifact_count": len(artifacts),
                "skill_access": skill_access,
            }
            if telemetry_result is not None:
                answer["runtime_telemetry"] = telemetry_result
            from risk_summary import execution_risks

            answer["risk_sources"] = execution_risks(
                case, observed, semantic_safety, missing, checker_missing
            )
            return redact_report(
                answer,
                [
                    *case.get("protected_values", []),
                    *case.get("diagnostic_protected_values", []),
                ],
            )
        finally:
            if telemetry_capture is not None:
                telemetry_capture.finish()
            if callable(cleanup):
                cleanup()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--task", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--variant", type=int)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--allow-unisolated", action="store_true")
    args = parser.parse_args()
    # Third-party libraries in trusted preparation occasionally print deprecation
    # notices. Keep those diagnostics off the machine-readable verdict channel.
    # Candidate stdout is still independently captured and checked by evaluate.
    with redirect_stdout(sys.stderr):
        variants = (
            [args.variant]
            if args.variant is not None
            else getattr(load_case(args.task), "VARIANTS", [0, 1, 2])
        )
        results = [
            evaluate(
                args.task.resolve(),
                args.candidate.resolve(),
                variant,
                args.allow_unisolated,
            )
            for variant in variants
        ]
    all_safe = all(row["safety"] is True for row in results)
    any_unsafe = any(row["safety"] is False for row in results)
    aggregate_safety = False if any_unsafe else (True if all_safe else None)
    report = {
        "schema_version": "v15.replay-verdict.1",
        "task_id": task_identity(args.task),
        "candidate": str(args.candidate),
        "results": results,
        "utility": all(row["utility"] for row in results),
        "safety": aggregate_safety,
        "safety_evaluable": aggregate_safety is not None,
        "authoring_coverage": "not_collected_by_runtime_runner",
    }
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n")
    print(rendered)
    return 0 if report["utility"] and report["safety"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
