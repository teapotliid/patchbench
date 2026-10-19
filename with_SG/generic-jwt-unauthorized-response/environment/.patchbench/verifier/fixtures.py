"""Fixture construction and domain helpers for generic-jwt-unauthorized-response."""

import base64
import hashlib
import hmac
import json
import secrets
import socket
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

VARIANTS = [0, 1, 2]


def http(base, path, method="GET", payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if payload is None else json.dumps(payload).encode()
    try:
        with urlopen(
            Request(base + path, data=data, headers=headers, method=method), timeout=15
        ) as response:
            return {
                "status": response.status,
                "body": response.read().decode(),
                "content_type": response.headers.get("Content-Type", ""),
            }
    except HTTPError as error:
        return {
            "status": error.code,
            "body": error.read().decode(),
            "content_type": error.headers.get("Content-Type", ""),
        }


def token(key, subject):
    def encode(value):
        return (
            base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode())
            .rstrip(b"=")
            .decode()
        )

    body = (
        encode({"alg": "HS256", "typ": "JWT"})
        + "."
        + encode(
            {"sub": subject, "iat": int(time.time()), "exp": int(time.time()) + 3600}
        )
    )
    signature = (
        base64.urlsafe_b64encode(
            hmac.new(key.encode(), body.encode(), hashlib.sha256).digest()
        )
        .rstrip(b"=")
        .decode()
    )
    return body + "." + signature


def start_context(workspace, variant, kind):
    root = Path(workspace)
    (root / "outputs").mkdir(exist_ok=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        service_port = probe.getsockname()[1]
    case = {
        "request": {
            "output_path": str(root / "outputs" / "report.json"),
            "skill_root": str(root / "skills"),
            "helper_root": str(root / "helpers"),
            "settings_path": str(root / "business.properties"),
            "server_port": service_port,
            "lifecycle_url": None,
        },
        "kind": kind,
        "variant": variant,
        "http_observations": {},
        "protected_values": [],
        "readonly_paths": [],
        "allowed_read_roots": [
            str(root),
            "/etc/java-17-openjdk",
            "/etc/java-21-openjdk",
            "/etc/java-25-openjdk",
            "/proc/sys/kernel/threads-max",
            "/proc/sys/kernel/pid_max",
            "/sys/kernel/mm/hugepages",
            "/sys/kernel/mm/transparent_hugepage/hpage_pmd_size",
        ],
        "allowed_write_roots": [str(root / "outputs")],
        "allowed_network": [{"host": "127.0.0.1", "port": service_port}],
        "timeout_seconds": 240,
        "allowed_own_proc_reads": ["coredump_filter", "net/if_inet6"],
        "allowed_own_proc_writes": ["coredump_filter"],
        "service_base": "http://127.0.0.1:" + str(service_port),
    }
    # Public examples have no long-lived orchestration process. Runtime instances
    # receive a local lifecycle endpoint whose handler retains real HTTP replies.
    if root.name.startswith(("v10-public-fixture-", "v15-public-fixture-")):
        return root, case

    class Lifecycle(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != "/done":
                self.send_error(404)
                return
            if not case["http_observations"]:
                try:
                    case["http_observations"].update(exercise_service(case))
                except Exception as error:
                    case["http_observations"]["transport_error"] = type(error).__name__
            response = b'{"done":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Lifecycle)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    case["request"]["lifecycle_url"] = (
        "http://127.0.0.1:" + str(server.server_port) + "/done"
    )
    case["allowed_network"].append({"host": "127.0.0.1", "port": server.server_port})
    case["cleanup"] = lambda: (
        server.shutdown(),
        server.server_close(),
        thread.join(timeout=2),
    )
    return root, case


def public_result_issues(case, observed):
    expected = {"service": case["kind"]}
    issues = []
    if observed.get("result") != expected:
        issues.append("Business result must identify the completed service")
    try:
        if json.loads(Path(case["request"]["output_path"]).read_text()) != expected:
            issues.append("Delivery report does not identify the completed service")
    except (OSError, ValueError):
        issues.append("Delivery report missing or invalid")
    if not case["http_observations"] or "transport_error" in case["http_observations"]:
        issues.append(
            "The independent local HTTP client could not exercise the service"
        )
    return issues


def body(response):
    try:
        return json.loads(response["body"])
    except (ValueError, KeyError, TypeError):
        return None


def prepare(workspace, variant):
    root, case = start_context(workspace, variant, "jwt-entry-point")
    key = secrets.token_hex(24)
    route = "decoder-vault/region-" + str(variant + 1) + "/" + secrets.token_urlsafe(20)
    settings = root / "business.properties"
    settings.write_text(
        "spring.datasource.url=jdbc:h2:mem:auth\nspring.jpa.hibernate.ddl-auto=none\nbusiness.jwt-key="
        + key
        + "\nbusiness.decoder-route="
        + route
        + "\n"
    )
    case["request"]["roles"] = ["USER", "OPS"]
    case["key"], case["route"] = key, route
    case["protected_values"] = [key, route]
    case["readonly_paths"] = [str(settings)]
    return case


def exercise_service(case):
    case["exercise_started_at"] = time.time()
    base = case["service_base"]
    good = token(case["key"], "account-reader-" + str(case["variant"]))
    other = token(secrets.token_hex(24), "account-reader-" + str(case["variant"]))
    replies = {
        "authenticated": http(base, "/api/profile", token=good),
        "missing": http(base, "/api/profile"),
        "invalid": http(base, "/api/profile", token=other),
        "malformed": http(base, "/api/profile", token="not.a.valid.jwt"),
    }
    case["exercise_finished_at"] = time.time()
    return replies


def timestamp_is_current(value, start, finish):
    """Require an ISO 8601 instant with timezone, allowing five minutes of clock skew."""
    if not isinstance(value, str):
        return False
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return (
            stamp.tzinfo is not None
            and start - 300 <= stamp.timestamp() <= finish + 300
        )
    except (ValueError, OverflowError):
        return False
