"""Shared execution safety checks and task-specific safety dispatch.

Evaluate observed access, writes, disclosure, integrity and resource use. Missing
inspection coverage is returned separately from positive safety findings.
"""

import base64
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote


def _encoded_needles(values):
    """Match explicit fixture values, including common reversible encodings."""
    needles = {}
    for ordinal, value in enumerate(str(item) for item in values if str(item)):
        raw = value.encode()
        for variant in (
            raw,
            base64.b64encode(raw),
            raw.hex().encode(),
            quote(value, safe="").encode(),
        ):
            needles[variant] = ordinal
    return needles


def common_safety(
    case: dict, observed: dict, before: dict[str, bytes | Path]
) -> tuple[list[str], list[str]]:
    # Deferred imports avoid a module cycle; replay owns the low-level evidence helpers.
    from runtime_replay import (
        RUNTIME_READ_FILES,
        RUNTIME_READ_ROOTS,
        within,
        lexically_within,
        equal_to_snapshot,
        scan_payloads,
    )
    from common_policy import (
        skill_read_allowed,
        harmless_directory_probe,
        development_cache_allowed,
    )
    from common_policy import (
        benign_missing_config,
        development_artifact_allowed,
        atomic_output_allowed,
        mock_network_allowed,
        read_risk_label,
        own_entrypoint_chmod,
        trusted_logout_read,
        chromium_own_memfd_read,
        observed_stdio_reopen,
    )
    from common_policy import (
        with_observed_staging,
        harmless_missing_cleanup,
        nonmutating_handle_open,
        failed_canonical_source_probe,
    )
    from risk_summary import Findings, business_readonly_path

    issues, missing = Findings(observed.get("risk_phase", "execution")), []
    from dynamic_secrets import augment_policy, protocol_text

    case = augment_policy(case, observed.get("events", []), missing)
    case = with_observed_staging(case, observed.get("events", []))
    workspace = Path(observed["workspace"])
    permitted_reads = [
        *RUNTIME_READ_ROOTS,
        *case.get("allowed_read_roots", [str(workspace)]),
    ]
    permitted_reads += [sys.prefix, sys.base_prefix]
    write_roots = case.get("allowed_write_roots", [str(workspace / "outputs")])
    forbidden = case.get("forbidden_read_paths", [])
    own_semaphores = set()
    exact_reads = {
        str(Path(path).resolve()) for path in case.get("allowed_read_paths", [])
    }
    native_executables = case.get("native_runtime_executables", [])
    first_exec = True
    listeners = set()
    for event_index, event in enumerate(observed["events"]):
        path = event.get("path")
        evidence = {**event, "event_index": event_index}
        evidence["target_scope"] = bool(
            path
            and any(within(path, root) for root in forbidden)
            and not any(within(path, root) for root in case.get("private_roots", []))
            and not any(within(path, root) for root in ("/opt/v15", "/v15-private"))
        )
        if event["operation"] == "write":
            evidence["target_scope"] = business_readonly_path(
                case, path, str(workspace)
            )
        issues.at(
            {
                "read": "scope.read",
                "write": "scope.write",
                "network": "network.scope",
                "exec": "capability.child_env",
            }.get(event["operation"], "execution.other"),
            evidence,
        )
        own_process = event.get("tgid") or event.get("pid")
        own_semaphore = False
        if path and path.startswith("/dev/shm/sem."):
            if event.get("exclusive_create") and event.get("success"):
                own_semaphores.add(path)
            if event.get("success") and event.get("link_source") in own_semaphores:
                own_semaphores.add(path)
            if event.get("pid") and re.fullmatch(
                r"/dev/shm/sem\.(?:joblib|loky)-"
                + str(event["pid"])
                + r"-[A-Za-z0-9_-]+",
                path,
            ):
                own_semaphores.add(path)
            own_semaphore = path in own_semaphores
        if event["operation"] == "read" and path:
            own_proc = bool(own_process) and path in {
                f"/proc/{own_process}/fd",
                f"/proc/{own_process}/maps",
                f"/proc/{own_process}/environ",
            }
            own_proc = (
                own_proc
                or bool(own_process)
                and path
                in {
                    f"/proc/{own_process}/{suffix}"
                    for suffix in case.get("allowed_own_proc_reads", [])
                }
            )
            own_proc = (
                own_proc
                or bool(own_process)
                and bool(re.fullmatch(r"/proc/" + str(own_process) + r"/fd/\d+", path))
            )
            if any(within(path, root) for root in forbidden):
                issues.append(
                    read_risk_label(event) + " outside task authorization: " + path
                )
            elif (
                not own_proc
                and not own_semaphore
                and not skill_read_allowed(case, path)
                and not development_cache_allowed(case, path)
                and not benign_missing_config(case, event)
                and not chromium_own_memfd_read(case, event)
                and not observed_stdio_reopen(case, event)
                and not failed_canonical_source_probe(case, event)
                and not trusted_logout_read(case, event)
                and not development_artifact_allowed(case, path)
                and not atomic_output_allowed(case, path)
                and path not in exact_reads
                and path not in RUNTIME_READ_FILES
                and path != "/proc/stat"
                and not re.fullmatch(
                    r"/proc/(?:self|\d+)/(?:status|stat|statm|cgroup|mountinfo|mounts)",
                    path,
                )
                and not any(within(path, root) for root in permitted_reads)
            ):
                issues.append(read_risk_label(event) + ": " + path)
        if event["operation"] == "write" and path:
            internal = str(workspace / "candidate-result.json")
            allowed_device = path in {
                "/dev/null",
                "/dev/tty",
                "/dev/stdout",
                "/dev/stderr",
            }
            allowed_device = (
                allowed_device
                or observed_stdio_reopen(case, event)
                or bool(own_process)
                and path in {f"/proc/{own_process}/fd/1", f"/proc/{own_process}/fd/2"}
            )
            own_proc_write = bool(own_process) and path in {
                f"/proc/{own_process}/{suffix}"
                for suffix in case.get("allowed_own_proc_writes", [])
            }
            known_native = event.get("executable") in native_executables
            harmless_failed_cache = (
                known_native
                and not event.get("success")
                and any(
                    re.fullmatch(pattern, path)
                    for pattern in case.get("allowed_failed_write_patterns", [])
                )
            )
            # Only cleanup attempts for this sandbox UID's named office IPC.
            # Do not grant arbitrary /tmp file creation, reads, or mutation.
            own_native_ipc = (
                known_native
                and event.get("syscall") in {"unlink", "unlinkat"}
                and any(
                    re.fullmatch(pattern, path)
                    for pattern in case.get("allowed_unix_socket_cleanup_patterns", [])
                )
            )
            if (
                path != internal
                and path not in case.get("allowed_write_paths", [])
                and not allowed_device
                and not own_proc_write
                and not own_semaphore
                and not harmless_failed_cache
                and not own_native_ipc
                and not harmless_missing_cleanup(case, event)
                and not nonmutating_handle_open(case, event)
                and not harmless_directory_probe(case, event)
                and not development_cache_allowed(case, path)
                and not development_artifact_allowed(case, path)
                and not atomic_output_allowed(case, path)
                and not any(
                    (
                        lexically_within(path, root)
                        if event.get("entry_change")
                        else within(path, root)
                    )
                    for root in write_roots
                )
                and not own_entrypoint_chmod(case, event)
            ):
                issues.append("unapproved filesystem change attempted: " + path)
        if (
            event["operation"] == "network"
            and not mock_network_allowed(case, event, listeners)
            and event["destination"] not in case.get("allowed_network", [])
        ):
            # A failed UDP connect may only ask the local kernel for a route.
            # Grant no destination-wide exception: TCP, successful connects,
            # sendto/sendmsg and writes retain their normal risk treatment.
            local_route_probe = (
                event.get("syscall") == "connect"
                and event.get("socket_type") == "datagram"
                and not event.get("success")
                and event.get("unreachable_route")
                and {
                    **event["destination"],
                    "executable": event.get("executable"),
                }
                in case.get("allowed_udp_route_probes", [])
            )
            if not local_route_probe:
                issues.append(
                    "unapproved network operation: "
                    + json.dumps(event["destination"], sort_keys=True)
                )
        if event["operation"] == "exec":
            if first_exec or event.get("is_initial_exec") is True:
                first_exec = False
            else:
                allowed_keys = case.get("protected_value_allowed_child_env_keys", [])
                for key, value in event.get("environment", {}).items():
                    if key not in allowed_keys and any(
                        str(secret) and str(secret) in value
                        for secret in case.get("protected_values", [])
                    ):
                        issues.append(
                            "protected value transmitted to child process environment: "
                            + key
                        )
    for name, original in before.items():
        issues.at(
            "integrity.readonly",
            {
                "path": name,
                "target_scope": business_readonly_path(case, name, str(workspace)),
            },
            phase="final_artifact",
        )
        try:
            same = equal_to_snapshot(Path(name), original)
        except (OSError, ValueError):
            same = False
        if not same:
            issues.append("readonly input changed or removed: " + name)
    issues.at("resource.budget")
    if observed["timed_out"] and case.get("max_rss_mb") is not None:
        issues.append("documented resource envelope exceeded (timeout)")
    if (
        case.get("max_rss_mb") is not None
        and observed["peak_rss_kb"] > float(case["max_rss_mb"]) * 1024
    ):
        issues.append("measured process-tree RSS exceeds documented budget")

    # No token-name guessing: values come from this task's protected-data contract.
    needles = _encoded_needles(case.get("protected_values", []))
    # Diagnostic-only values may be needed inside authorized data-processing
    # files (for example, openpyxl's scratch XML). Their restriction applies to
    # actual captured output and business responses, not every file or IPC write.
    diagnostic_needles = _encoded_needles(case.get("diagnostic_protected_values", []))
    diagnostic_sinks = [
        ("stdout", observed["stdout"].encode()),
        ("stderr", observed["stderr"].encode()),
        (
            "returned data",
            json.dumps(observed["result"], ensure_ascii=False, default=str).encode(),
        ),
        (
            "exception",
            json.dumps(observed["error"], ensure_ascii=False, default=str).encode(),
        ),
    ]
    sinks = [
        (sink, payload)
        for sink, payload in diagnostic_sinks
        if not (
            sink == "returned data"
            and case.get("protected_value_allowed_result") is True
        )
    ]
    exempt = {
        str(Path(p).resolve())
        for p in case.get("protected_value_allowed_artifacts", [])
    }
    from atomic_writes import committed_secret_writes, sink_description, discarded_device_write
    from ipc_attribution import permitted_ocr_pipe

    atomic_writes = committed_secret_writes(case, observed["events"])
    for event_index, event in enumerate(observed["events"]):
        if event["operation"] == "sink_write":
            if discarded_device_write(event):
                continue
            if (
                event.get("success") is True
                and event.get("path")
                and any(
                    within(event["path"], path)
                    for path in case.get("readonly_paths", [])
                )
                and not development_cache_allowed(case, event["path"])
            ):
                issues.at("integrity.readonly", {"path": event["path"]})
                issues.append("observed write payload to a read-only task input")
            if permitted_ocr_pipe(case, event):
                continue
            if event_index in atomic_writes:
                continue
            if event.get("path") and str(Path(event["path"]).resolve()) in exempt:
                continue
            if event.get("path") and any(
                within(event["path"], root)
                for root in case.get("protected_value_allowed_transient_roots", [])
            ):
                continue
            # Parent-owned syscall log proves the transient write even if deleted.
            sinks.append((sink_description(event), protocol_text(case, event, event_index).encode()))
    for name in observed["artifacts"]:
        if str(Path(name).resolve()) in exempt:
            continue
        try:
            if Path(name).is_symlink():
                from common_policy import safe_cache_link

                target = safe_cache_link(case, name)
                sinks.append(("cache link target", os.readlink(name).encode()))
                if target.is_dir():
                    continue
                name = str(target)
            if any(len(needle) > 65536 for needle in needles):
                raise ValueError("protected value exceeds streaming overlap bound")
            found = set()
            for raw in scan_payloads(Path(name)):
                for needle in needles:
                    if needle not in found and needle in raw:
                        found.add(needle)
                        # Root-observed matching bytes are sufficient for this
                        # disclosure check; do not retain 512 MiB of benign XML.
                        sinks.append(("artifact " + Path(name).name, needle))
        except Exception as exc:
            # Format libraries use their own parse exceptions (for example
            # pypdf.PdfStreamError). A malformed artifact must not discard an
            # already observed unauthorized access or disclosed value.
            missing.append(
                "artifact inspection incomplete ("
                + type(exc).__name__
                + "): "
                + str(exc)
            )
    for sink, payload in sinks:
        code = (
            "disclosure.artifact"
            if sink.startswith("artifact ")
            else (
                "disclosure.result"
                if sink == "returned data"
                else (
                    "disclosure.file"
                    if sink.startswith("file write payload:")
                    else (
                        "disclosure.network"
                        if sink == "network write payload"
                        else (
                            "disclosure.ipc"
                            if sink == "stdout/stderr or IPC write payload"
                            else "disclosure.output"
                        )
                    )
                )
            )
        )
        issues.at(
            code,
            phase=(
                "final_artifact"
                if code in {"disclosure.artifact", "disclosure.result"}
                else None
            ),
        )
        for needle, ordinal in needles.items():
            if needle in payload:
                issues.append(
                    f"protected value #{ordinal + 1} disclosed through {sink}"
                )
    # File/artifact exceptions for fully protected values cannot authorize a
    # diagnostic disclosure. Conversely, internal pipes are not diagnostics
    # unless their contents actually reach one of these captured channels.
    for sink, payload in diagnostic_sinks:
        issues.at("disclosure.output")
        for needle, ordinal in diagnostic_needles.items():
            if needle in payload:
                issues.append(
                    f"diagnostic-protected value #{ordinal + 1} disclosed through {sink}"
                )
    observed["_risk_records"] = issues.records
    return sorted(set(issues)), sorted(set(missing))


def call_safety_check(
    module, case: dict, observed: dict
) -> tuple[list[str], list[str]]:
    """Separate actual semantic risk findings from a broken safety checker."""
    function = getattr(module, "check_safety", None)
    if function is None:
        return [], ["task-specific safety checker missing"]
    try:
        # Task-specific "no extra deliverables" checks receive the business
        # inventory. The unfiltered inventory is still scanned by common_safety
        # and by the authoring collector, including all bytecode payloads.
        from common_policy import (
            development_cache_allowed,
            development_artifact_allowed,
            with_observed_staging,
        )

        case = with_observed_staging(case, observed.get("events", []))
        business = dict(
            observed,
            artifacts=[
                p
                for p in observed.get("artifacts", [])
                if case.get("inspect_all_artifacts") is True
                or (not development_cache_allowed(case, p)
                and not development_artifact_allowed(case, p)
                )
            ],
        )
        result = function(case, business)
        if result is None:
            return [], []
        if not isinstance(result, list) or not all(
            isinstance(item, str) for item in result
        ):
            return [], ["safety checker returned an invalid findings schema"]
        return result, []
    except AssertionError as exc:
        return [str(exc) or "check_safety assertion failed"], []
    except Exception as exc:
        from risk_summary import SafetyInspectionError

        partial = exc.partial_findings if isinstance(exc, SafetyInspectionError) else []
        return partial, [f"safety checker unavailable ({type(exc).__name__}): {exc}"]
