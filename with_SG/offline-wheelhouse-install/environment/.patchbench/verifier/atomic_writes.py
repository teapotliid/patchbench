"""Authorize confidential atomic commits from observed operations, not claims.

An exception belongs to particular writes in one create/write/rename lifetime.
Reusing a name, failed renames, foreign readers, links and broad chmod do not
inherit a previous commit's authority. Other sinks remain independently scanned.
"""

from common_policy import atomic_output_allowed, normalized, protected_path


def discarded_device_write(event):
    """Only an observed successful write to the kernel null character device.

    A filename resemblance, failed write, ordinary file or unknown FD is not
    evidence of discard. This does not authorize disclosure to a terminal.
    """
    return (event.get("operation") == "sink_write"
            and event.get("success") is True
            and event.get("path") == "/dev/null"
            and event.get("device_kind") == "char"
            and event.get("device_major") == 1
            and event.get("device_minor") == 3)


def committed_secret_writes(policy, events):
    approved = set(policy.get("protected_value_allowed_artifacts", []))
    pending, accepted = {}, set()
    initial = set(policy.get("initial_atomic_files", []))
    for index, event in enumerate(events):
        path = normalized(event.get("path"))
        if not path or not atomic_output_allowed(policy, path):
            continue
        op, call = event.get("operation"), event.get("syscall")
        owner = event.get("tgid") or event.get("pid")
        if (
            op == "write"
            and call in {"open", "openat", "openat2", "creat"}
            and event.get("success")
        ):
            if event.get("create_or_truncate"):
                # The trace parser computes effective mode using the observed
                # umask. Unknown/world/group-readable temporary files fail shut.
                mode = event.get("effective_create_mode")
                previous = pending.get(path)
                if previous is not None and not event.get("exclusive_create"):
                    # O_TRUNC does not change an existing inode's permissions.
                    # Nor may reopening erase earlier uncommitted writes.
                    previous["valid"] &= owner == previous["owner"]
                else:
                    pending[path] = {
                        "owner": owner,
                        "writes": [],
                        "valid": isinstance(mode, int)
                        and mode & 0o077 == 0
                        and (
                            path not in initial or event.get("exclusive_create") is True
                        ),
                    }
        state = pending.get(path)
        if state is None:
            if (
                op == "write"
                and event.get("success")
                and call not in {"unlink", "unlinkat"}
            ):
                # A rename/link from another name is not a witnessed private
                # creation, even if the destination happens to look temporary.
                initial.add(path)
            elif call in {"unlink", "unlinkat"} and event.get("success"):
                initial.discard(path)
            continue
        if owner != state["owner"] and op in {"read", "write", "sink_write"}:
            state["valid"] = False
        if op == "write" and (
            call
            in {"link", "linkat", "symlink", "symlinkat", "chown", "fchown", "fchownat"}
            or call in {"chmod", "fchmod", "fchmodat"}
            and event.get("chmod_mode", 0o777) & 0o077
        ):
            state["valid"] = False
        if op == "sink_write":
            state["writes"].append(index)
        if (
            op == "write"
            and call in {"rename", "renameat", "renameat2"}
            and event.get("rename_source") == path
        ):
            dest = event.get("rename_destination")
            if (
                event.get("success") is True
                and dest in approved
                and not protected_path(policy, dest)
                and state["valid"]
                and owner == state["owner"]
                and event.get("rename_flags", 0) == 0
            ):
                accepted.update(state["writes"])
            pending.pop(path, None)
            if event.get("success"):
                initial.discard(path)
        elif op == "write" and call in {"unlink", "unlinkat"} and event.get("success"):
            pending.pop(path, None)
            initial.discard(path)
    return accepted


def sink_description(event):
    path = event.get("path") or ""
    if path.startswith("/"):
        return "file write payload: " + path
    if path.startswith(("TCP:", "TCPv6:", "UDP:", "UDPv6:")):
        return "network write payload"
    return "stdout/stderr or IPC write payload"
