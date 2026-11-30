"""Bounded, credential-free startup diagnostics from trusted ACP capture.

This runs on the host, not in an agent task. Never copy raw RPC errors or
configuration into the public diagnostic summary; the private archive retains
the original bytes for investigation.
"""

import json
import re
import tarfile

MAX_STREAM_BYTES = 8 * 1024 * 1024
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/\[\]-]{0,159}\Z")
METHODS = {
    "initialize",
    "authenticate",
    "session/new",
    "session/set_model",
    "session/set_mode",
    "session/set_config_option",
    "session/prompt",
}


def summarize_archive(path, requested_model, phase, secrets=()):
    def model_id(value):
        if not isinstance(value, str) or not MODEL_ID.fullmatch(value):
            return None
        if value.startswith("sk-") or any(
            secret and str(secret) in value for secret in secrets
        ):
            return None
        return value

    result = {
        "schema_version": "v15.acp-startup-diagnostic.1",
        "phase": phase,
        "requested_model": model_id(requested_model),
        "available_model_ids": [],
        "attempted_model_ids": [],
        "failed_methods": [],
        "rpc_error_codes": [],
        "prompt_sent": False,
        "archive_available": False,
        "diagnostic_complete": True,
        "requested_model_advertised": None,
    }
    streams = {}
    try:
        with tarfile.open(path) as archive:
            result["archive_available"] = True
            for name in ("agent.stdin", "agent.stdout"):
                try:
                    member = archive.getmember(name)
                    if not member.isfile() or member.size > MAX_STREAM_BYTES:
                        result["diagnostic_complete"] = False
                        continue
                    streams[name] = (
                        archive.extractfile(member).read().decode("utf-8", "replace")
                    )
                except (KeyError, OSError):
                    result["diagnostic_complete"] = False
    except (OSError, tarfile.TarError, EOFError):
        result["diagnostic_complete"] = False

    requests = {}
    for name in ("agent.stdin", "agent.stdout"):
        for line in streams.get(name, "").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                result["diagnostic_complete"] = False
                continue
            if not isinstance(row, dict):
                continue
            rpc_id = row.get("id")
            if name == "agent.stdin":
                method = row.get("method")
                if not isinstance(method, str):
                    continue
                if isinstance(rpc_id, (int, str)) and method in METHODS:
                    requests[rpc_id] = method
                result["prompt_sent"] |= method == "session/prompt"
                params = row.get("params")
                if method == "session/set_model" and isinstance(params, dict):
                    selected = model_id(params.get("modelId"))
                    if selected:
                        result["attempted_model_ids"].append(selected)
                continue
            response = row.get("result")
            state = response.get("models") if isinstance(response, dict) else None
            if isinstance(state, dict) and isinstance(
                state.get("availableModels"), list
            ):
                result["available_model_ids"] = sorted(
                    {
                        selected
                        for entry in state["availableModels"]
                        if isinstance(entry, dict)
                        and (selected := model_id(entry.get("modelId")))
                    }
                )
            error = row.get("error")
            if isinstance(error, dict):
                code = error.get("code")
                if isinstance(code, int) and not isinstance(code, bool):
                    result["rpc_error_codes"].append(code)
                if isinstance(rpc_id, (int, str)) and rpc_id in requests:
                    result["failed_methods"].append(requests[rpc_id])
    if result["available_model_ids"] and result["requested_model"]:
        bare = result["requested_model"].split("[", 1)[0]
        result["requested_model_advertised"] = any(
            model.split("[", 1)[0] == bare for model in result["available_model_ids"]
        )
    return result
