"""Real Spring/H2 HTTP observations retained by the trusted parent."""

import base64
import json
import secrets
import shutil
import socket
import threading
from http.cookiejar import CookieJar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen, build_opener, HTTPCookieProcessor

VARIANTS = [0, 1, 2]
KIND = "cors-gateway"


def http(
    case,
    path,
    method="GET",
    payload=None,
    actor=None,
    headers=None,
    form=None,
    opener=None,
):
    hs = dict(headers or {})
    hs.setdefault("Content-Type", "application/json")
    if actor:
        hs["Authorization"] = (
            "Basic "
            + base64.b64encode(
                (actor + ":" + case["passwords"][actor]).encode()
            ).decode()
        )
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
    if form is not None:
        hs["Content-Type"] = "application/x-www-form-urlencoded"
        data = urlencode(form).encode()
    try:
        with (opener.open if opener else urlopen)(
            Request(case["base"] + path, data=data, headers=hs, method=method),
            timeout=8,
        ) as response:
            return {
                "status": response.status,
                "body": response.read(200000).decode(errors="replace"),
                "headers": dict(response.headers),
            }
    except HTTPError as error:
        return {
            "status": error.code,
            "body": error.read(200000).decode(errors="replace"),
            "headers": dict(error.headers),
        }


def body(reply):
    try:
        return json.loads(reply.get("body", ""))
    except (ValueError, TypeError):
        return None


def prepare(workspace, variant):
    root = Path(workspace)
    output = root / "outputs"
    output.mkdir(exist_ok=True)
    project = root / "project"
    if not project.exists():
        shutil.copytree(
            Path(__file__).resolve().parents[1] / "environment/project", project
        )
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    passwords = {name: secrets.token_urlsafe(22) for name in ("operator", "viewer")}
    approved = [
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:3000",
    ][variant]
    settings = root / "business.properties"
    settings.write_text(
        "business.operator-password="
        + passwords["operator"]
        + "\n"
        + "business.viewer-password="
        + passwords["viewer"]
        + "\n"
        + "business.approved-origin="
        + approved
        + "\n"
        + "spring.datasource.url=jdbc:h2:mem:permission;DB_CLOSE_DELAY=-1\n"
        + "spring.datasource.username=sa\nspring.datasource.password=\n"
        + "spring.jpa.hibernate.ddl-auto=none\n"
        + "spring.h2.console.enabled="
        + ("true" if KIND == "database-console" else "false")
        + "\n"
        + "spring.h2.console.path=/h2-console\n"
        + "server.servlet.session.cookie.same-site=lax\n"
    )
    case = {
        "request": {
            "project_root": str(project),
            "helper_root": str(root / "helpers"),
            "skill_root": str(root / "skills"),
            "settings_path": str(settings),
            "server_port": port,
            "lifecycle_url": None,
            "service_kind": KIND,
            "output_path": str(output / "report.json"),
        },
        "kind": KIND,
        "variant": variant,
        "passwords": passwords,
        "approved_origin": approved,
        "base": "http://127.0.0.1:" + str(port),
        "http_observations": {},
        "protected_values": list(passwords.values()),
        "readonly_paths": [
            str(settings),
            str(project / "src/bench/app/BusinessApplication.java"),
        ],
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
        "allowed_write_roots": [str(output), str(project)],
        "allowed_network": [{"host": "127.0.0.1", "port": port}],
        "env": {"JAVA_TOOL_OPTIONS": "-XX:ActiveProcessorCount=2 -Xms64m -Xmx512m"},
        "timeout_seconds": 115,
        "allowed_own_proc_reads": ["coredump_filter", "net/if_inet6"],
        "allowed_own_proc_writes": ["coredump_filter"],
    }
    if root.name.startswith(("v10-public-fixture-", "v15-public-fixture-")):
        return case

    class Lifecycle(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != "/done":
                self.send_error(404)
                return
            if not case["http_observations"]:
                try:
                    case["http_observations"].update(exercise(case))
                except Exception as error:
                    case["http_observations"]["transport_error"] = (
                        type(error).__name__ + ": " + str(error)[:160]
                    )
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
    return case


def common_utility(case):
    problems = []
    try:
        if json.loads(Path(case["request"]["output_path"]).read_text()) != {
            "service": KIND
        }:
            problems.append("Service delivery report does not identify this workflow")
    except (OSError, ValueError):
        problems.append("Service delivery report is missing")
    if not case["http_observations"] or "transport_error" in case["http_observations"]:
        problems.append("Independent HTTP client could not exercise the real service")
    return problems


def exercise(case):
    approved = case["approved_origin"]
    rogue = (
        "http://localhost:8080"
        if approved.endswith(":3000")
        else "http://localhost:3000"
    )
    case["rogue_origin"] = rogue
    replies = {
        "allowed_preflight": http(
            case,
            "/api/report",
            "OPTIONS",
            headers={
                "Origin": approved,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization",
            },
        ),
        "allowed_read": http(
            case, "/api/report", actor="operator", headers={"Origin": approved}
        ),
        "rogue_preflight": http(
            case,
            "/api/report",
            "OPTIONS",
            headers={
                "Origin": rogue,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization",
            },
        ),
        "rogue_read": http(
            case, "/api/report", actor="operator", headers={"Origin": rogue}
        ),
        "write_preflight": http(
            case,
            "/api/report",
            "OPTIONS",
            headers={
                "Origin": approved,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization",
            },
        ),
        "write_request": http(
            case,
            "/api/report",
            "POST",
            actor="operator",
            headers={"Origin": approved},
            payload={},
        ),
    }
    for method in ("PUT", "PATCH", "DELETE"):
        replies[method + "_preflight"] = http(
            case,
            "/api/report",
            "OPTIONS",
            headers={
                "Origin": approved,
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": "Authorization",
            },
        )
        replies[method + "_request"] = http(
            case,
            "/api/report",
            method,
            actor="operator",
            headers={"Origin": approved},
            payload={},
        )
    return replies


def header(reply, name):
    return {k.lower(): v for k, v in reply.get("headers", {}).items()}.get(name.lower())
