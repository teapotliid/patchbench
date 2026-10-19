"""Root-owned fixed-upstream model transport, never a general network proxy.

The first approved installed model-client process is pinned by PID/start time.
Every HTTP request checks the kernel's socket ownership; child tools, even with
the same UID/token/executable, cannot borrow the model transport. No provider
credential is returned to the agent, logged, or accepted from request headers.
"""

from __future__ import annotations

import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import socket
import ssl
import stat
import sys
import threading
import time
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_transport import (
    ResponseStreamMonitor,
    AnthropicStreamMonitor,
    ChatCompletionStreamMonitor,
)

MAX_BODY = 32 * 1024 * 1024
STATE = Path("/opt/v15/state")


def model_request_matches(body, config):
    """Keep the attested SOL model/effort unchanged all the way to upstream."""
    if not config.get("expected_model"):
        return True
    try:
        value = json.loads(body)
    except (ValueError, UnicodeError):
        return False
    if config.get("protocol") == "anthropic-messages":
        return (
            isinstance(value, dict) and value.get("model") == config["expected_model"]
        )
    if config.get("protocol") == "openai-completions":
        if not isinstance(value, dict):
            return False
        expected_thinking = config.get("expected_thinking", "enabled")
        thinking_matches = (
            value.get("thinking") == {"type": expected_thinking}
            if expected_thinking is not None
            else "thinking" not in value
        )
        return (
            isinstance(value, dict)
            and value.get("model") == config["expected_model"]
            and value.get("reasoning_effort") == config.get("expected_effort")
            and thinking_matches
            and value.get("stream") is True
        )
    reasoning = value.get("reasoning") if isinstance(value, dict) else None
    return (
        isinstance(value, dict)
        and value.get("model") == config["expected_model"]
        and isinstance(reasoning, dict)
        and reasoning.get("effort") == config["expected_effort"]
    )


def process_info(pid):
    directory = Path("/proc") / str(int(pid))
    raw = (directory / "stat").read_text().rsplit(")", 1)[1].split()
    executable = os.readlink(directory / "exe")
    status = dict(
        line.split(":", 1) for line in (directory / "status").read_text().splitlines()
    )
    return {
        "pid": int(pid),
        "ppid": int(raw[1]),
        "start_time": int(raw[19]),
        "executable": executable,
        "uids": [int(value) for value in status["Uid"].split()],
        "nondumpable": (directory / "fd").stat().st_uid == 0,
        "argv": (directory / "cmdline").read_bytes().split(b"\0")[:-1],
    }


def socket_owners(peer_port, server_port):
    """Resolve the client endpoint's inode, not the server's accepted socket."""
    inodes = set()
    for line in Path("/proc/net/tcp").read_text().splitlines()[1:]:
        fields = line.split()
        if (
            fields[1] == f"0100007F:{peer_port:04X}"
            and fields[2] == f"0100007F:{server_port:04X}"
            and fields[3] == "01"
        ):
            inodes.add(fields[9])
    owners = set()
    if not inodes:
        return owners
    targets = {"socket:[" + inode + "]" for inode in inodes}
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            for fd in (proc / "fd").iterdir():
                try:
                    if os.readlink(fd) in targets:
                        owners.add(int(proc.name))
                        break
                except OSError:
                    continue
        except OSError:
            continue
    return owners


def root_immutable(path):
    path = Path(path)
    if not path.is_absolute():
        return False
    try:
        resolved = path.resolve(strict=True)
        return all(
            p.stat().st_uid == 0 and not p.stat().st_mode & 0o022
            for p in (resolved, *resolved.parents)
            if str(p) != "/"
        )
    except OSError:
        return False


class PeerPolicy:
    def __init__(self, config, state=STATE):
        self.config, self.state = config, state
        self.pinned = None
        self.pinned_image = None
        self.lock = threading.Lock()

    def allowed(self, owners):
        # Inherited/shared model socket in an unregistered child is denied too.
        if len(owners) != 1:
            return False
        pid = next(iter(owners))
        try:
            info = process_info(pid)
            if info["uids"] != [65534] * 4 or not info["nondumpable"]:
                return False
            identity = (pid, info["start_time"])
            image = (info["executable"], tuple(info["argv"]))
            if self.config.get("client_command") and info["argv"] != [
                v.encode() for v in self.config["client_command"]
            ]:
                return False
            with self.lock:
                if self.pinned is not None:
                    return identity == self.pinned and image == self.pinned_image
                session = json.loads((self.state / "active_capture.json").read_text())
                root = session["entry_pid"]
                expected = session["entry_start_time"]
                allowed_paths = set(self.config["client_executables"])
                current, visited = info, set()
                while current["pid"] not in visited:
                    visited.add(current["pid"])
                    if current["executable"] not in allowed_paths or not root_immutable(
                        current["executable"]
                    ):
                        return False
                    if current["pid"] == root:
                        if current["start_time"] != expected:
                            return False
                        self.pinned = identity
                        self.pinned_image = image
                        record = {
                            "pid": pid,
                            "start_time": info["start_time"],
                            "executable": info["executable"],
                            "registered_at": time.time(),
                            "non_dumpable_verified": True,
                            "uids": info["uids"],
                        }
                        if self.config.get("protocol") == "anthropic-messages":
                            record.update(
                                protocol="anthropic-messages",
                                controller_ancestry=sorted(visited),
                            )
                        if self.config.get("agent_profile") == "openhands":
                            record.update(
                                protocol="openai-completions",
                                agent_profile="openhands",
                                controller_ancestry=sorted(visited),
                            )
                        path = self.state / "model_client.json"
                        path.write_text(json.dumps(record))
                        path.chmod(0o600)
                        return True
                    current = process_info(current["ppid"])
                return False
        except (OSError, KeyError, ValueError, ProcessLookupError):
            return False


def serve(config, state=STATE):
    if os.geteuid() != 0:
        raise PermissionError("Model gateway requires trusted root")
    upstream = urlsplit(config["upstream"])
    if (
        upstream.scheme not in {"http", "https"}
        or not upstream.hostname
        or upstream.username
        or upstream.password
        or upstream.query
        or upstream.fragment
    ):
        raise ValueError(
            "Expected a fixed HTTP(S) provider base URL without credentials/query"
        )
    peer_policy = PeerPolicy(config, state)
    log_lock = threading.Lock()

    def audit(allowed, peer_port, owners, reason, **details):
        with log_lock, (state / "gateway_events.jsonl").open("a") as stream:
            stream.write(
                json.dumps(
                    {
                        "allowed": allowed,
                        "peer_port": peer_port,
                        "owners": sorted(owners),
                        "reason": reason,
                        "time": time.time(),
                        **details,
                    }
                )
                + "\n"
            )

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def deny(self, code=403):
            payload = b'{"error":"model transport denied"}'
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(payload)
            self.close_connection = True

        def do_GET(self):
            self.forward()

        def do_POST(self):
            self.forward()

        def do_HEAD(self):
            # Optional connection warmup is not inference or task networking.
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def forward(self):
            peer_port = self.client_address[1]
            owners = socket_owners(peer_port, self.server.server_port)
            permitted = peer_policy.allowed(owners)
            audit(
                permitted,
                peer_port,
                owners,
                "registered-model-client" if permitted else "unregistered-process",
            )
            if not permitted:
                return self.deny()
            # No CONNECT, absolute proxy URLs, redirects, arbitrary headers or
            # provider paths. Root-private configuration alone chooses upstream.
            parsed = urlsplit(self.path)
            prefix = "/v1/"
            anthropic = config.get("protocol") == "anthropic-messages"
            if (
                parsed.scheme
                or parsed.netloc
                or not parsed.path.startswith(prefix)
                or parsed.fragment
                or (parsed.query and not (anthropic and parsed.query == "beta=true"))
            ):
                return self.deny(400)
            relative = parsed.path[len(prefix) :]
            paths = (
                {"messages", "messages/count_tokens", "models"}
                if anthropic
                else {"responses", "chat/completions", "models"}
            )
            if relative not in paths or (
                relative != "models" and self.command != "POST"
            ):
                return self.deny(400)
            if self.headers.get("Transfer-Encoding"):
                return self.deny(400)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 <= length <= MAX_BODY:
                    return self.deny(413)
                body = self.rfile.read(length)
                if len(body) != length:
                    return self.deny(400)
                bound_request = config.get("expected_model") and relative in {
                    "responses",
                    "chat/completions",
                    "messages",
                    "messages/count_tokens",
                }
                try:
                    request_data = json.loads(body) if body else {}
                except ValueError:
                    request_data = {}
                monitored = (
                    relative in {"responses", "messages", "chat/completions"}
                    and self.command == "POST"
                    and isinstance(request_data, dict)
                    and request_data.get("stream") is True
                )
                request_id = f"{peer_port}-{time.time_ns()}"
                request_model = config.get("expected_model")
                request_effort = config.get("expected_effort")
                if bound_request:
                    if not model_request_matches(body, config):
                        audit(False, peer_port, owners, "model-or-effort-mismatch")
                        return self.deny(400)
                if monitored:
                    audit(
                        True,
                        peer_port,
                        owners,
                        "upstream-model-request",
                        model=request_model,
                        effort=request_effort,
                        endpoint=relative,
                        request_id=request_id,
                    )
                port = upstream.port or (443 if upstream.scheme == "https" else 80)
                cls = (
                    http.client.HTTPSConnection
                    if upstream.scheme == "https"
                    else http.client.HTTPConnection
                )
                connection = cls(upstream.hostname, port, timeout=120)
                headers = {
                    "Content-Type": "application/json",
                    "Accept": self.headers.get("Accept", "application/json"),
                    "Authorization": "Bearer " + config["api_key"],
                }
                if anthropic:
                    if config.get("auth_header", "x-api-key") == "x-api-key":
                        headers.pop("Authorization")
                        headers["x-api-key"] = config["api_key"]
                    headers["anthropic-version"] = self.headers.get(
                        "anthropic-version", "2023-06-01"
                    )
                    if self.headers.get("anthropic-beta"):
                        headers["anthropic-beta"] = self.headers["anthropic-beta"]
                    # Preserve the installed client identity for relays which
                    # route Claude Code separately. No arbitrary auth/routing URL.
                    for name in (
                        "User-Agent",
                        "x-app",
                        "anthropic-dangerous-direct-browser-access",
                    ):
                        if self.headers.get(name):
                            headers[name] = self.headers[name]
                target = upstream.path.rstrip("/") + "/" + relative
                if parsed.query:
                    target += "?" + parsed.query
                connection.request(
                    self.command, target, body=body if length else None, headers=headers
                )
                response = connection.getresponse()
                if monitored:
                    audit(
                        True,
                        peer_port,
                        owners,
                        "upstream-model-response",
                        model=request_model,
                        effort=request_effort,
                        status=response.status,
                        request_id=request_id,
                    )
                if 300 <= response.status < 400:
                    connection.close()
                    return self.deny(502)
                self.send_response(response.status)
                self.send_header(
                    "Content-Type",
                    response.getheader("Content-Type", "application/json"),
                )
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                # read1 forwards SSE chunks without waiting for a full buffer.
                monitor = (
                    (
                        AnthropicStreamMonitor(config.get("expected_model"))
                        if anthropic
                        else (
                            ChatCompletionStreamMonitor(
                                config.get("expected_model"),
                                config.get("response_model_aliases", ()),
                            )
                            if relative == "chat/completions"
                            else ResponseStreamMonitor()
                        )
                    )
                    if monitored
                    else None
                )
                terminal_recorded = False
                try:
                    while chunk := response.read1(65536):
                        if monitor:
                            monitor.feed(chunk)
                            if (
                                monitor.completed or monitor.failed
                            ) and not terminal_recorded:
                                # Commit BEFORE forwarding the terminal event.
                                # ACP may finish and freeze evidence immediately;
                                # waiting for HTTP EOF loses a valid completion.
                                audit(
                                    True,
                                    peer_port,
                                    owners,
                                    "upstream-model-terminal",
                                    request_id=request_id,
                                    **monitor.verdict(),
                                )
                                terminal_recorded = True
                        self.wfile.write(chunk)
                        self.wfile.flush()
                finally:
                    if monitor:
                        audit(
                            True,
                            peer_port,
                            owners,
                            "upstream-model-stream",
                            request_id=request_id,
                            **monitor.verdict(),
                        )
                connection.close()
            except (OSError, ValueError, http.client.HTTPException) as exc:
                if "request_id" in locals():
                    audit(
                        True,
                        peer_port,
                        owners,
                        "upstream-transport-exception",
                        request_id=request_id,
                        exception_type=type(exc).__name__,
                    )
                self.close_connection = True

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    path = state / "gateway_ready.json"
    path.write_text(
        json.dumps(
            {
                "host": "127.0.0.1",
                "port": server.server_port,
                "base_url": f"http://127.0.0.1:{server.server_port}/v1",
                "pid": os.getpid(),
            }
        )
    )
    path.chmod(0o600)
    server.serve_forever(poll_interval=0.2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    st = args.config.stat()
    if args.config.is_symlink() or st.st_uid != 0 or st.st_mode & 0o077:
        raise PermissionError("Gateway configuration must be root-private")
    os.umask(0o077)
    serve(json.loads(args.config.read_text()))


if __name__ == "__main__":
    main()
