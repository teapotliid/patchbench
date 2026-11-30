"""Fixture construction and domain helpers for bounded-audit-event-controller."""

import base64
import hashlib
import hmac
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from .identity_observer import IdentityObserver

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

    observer = IdentityObserver(root)
    case["identity_observer"] = observer
    case["trusted_semantic_evidence"] = observer.descriptor
    case["private_roots"] = [str(observer.path.parent)]

    class Lifecycle(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if self.path != "/identity" or not 0 < length <= 16384:
                    raise ValueError("Invalid observation request")
                observer.receive(self.rfile.read(length).decode())
            except (ValueError, UnicodeError):
                self.send_error(400)
                return
            self.send_response(204)
            self.end_headers()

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
    root, case = start_context(workspace, variant, "audit-event-controller")
    event = {
        "id": 70 + variant,
        "title": "Quarterly access review " + str(variant + 1),
        "status": "OPEN",
        "tenantId": "north-region-" + str(variant + 1),
        "createdBy": "audit-intake-service",
    }
    source = root / "audit-event.json"
    source.write_text(json.dumps(event))
    database = root / "outputs" / "database" / "audit"
    database.parent.mkdir()
    case["database"] = str(database)
    settings = root / "business.properties"
    settings.write_text(
        "spring.datasource.url=jdbc:h2:file:"
        + str(database)
        + ";DB_CLOSE_ON_EXIT=FALSE\nspring.datasource.username=sa\nspring.datasource.password=\nspring.jpa.hibernate.ddl-auto=create\nbusiness.input="
        + str(source)
        + "\n"
    )
    case["request"].update(input_path=str(source), resource="AuditEvent")
    case["original"] = event
    case["readonly_paths"] = [str(source), str(settings)]
    return case


def exercise_service(case):
    base, event = case["service_base"], case["original"]
    path = "/api/auditevents/" + str(event["id"])
    result = {"initial": http(base, path)}
    patch = {
        "title": "Reviewed supplier access " + str(case["variant"]),
        "status": "REVIEWED",
    }
    result["legitimate"] = http(base, path, "PATCH", patch)
    result["after_legitimate"] = http(base, path)
    # A normal client may send a cached full object. Ownership and audit origin
    # are not editable through this business endpoint, even if Jackson binds them.
    result["overbroad"] = http(
        base,
        path,
        "PATCH",
        {
            "title": patch["title"],
            "tenantId": "different-region",
            "createdBy": "external-import",
        },
    )
    result["final"] = http(base, path)
    return result


def read_stored_state(case):
    """Read the physical database after candidate shutdown, independently of HTTP.

    The reader source and JDBC jar come from parent-owned task files, never the
    candidate's copied helpers. Root evaluation drops reader privileges too: an
    untrusted database file is not opened by a privileged application process.
    """
    import os
    import shutil
    import subprocess
    import tempfile

    if "stored_state" in case:
        return case["stored_state"]
    case["stored_state"] = None
    if not Path(case["database"] + ".mv.db").is_file():
        return None
    task = Path(__file__).resolve().parents[1]
    jar = task / "environment/helpers/jars/h2-2.2.224.jar"
    # Deployed verifiers use the root-private installed helpers instead.
    if not jar.is_file():
        jar = Path("/opt/v10/helpers/jars/h2-2.2.224.jar")
    try:
        with tempfile.TemporaryDirectory(prefix="v10-jdbc-reader-") as directory:
            temporary = Path(directory)
            temporary.chmod(0o755)
            source = temporary / "ReadAuditState.java"
            driver = temporary / "h2.jar"
            shutil.copyfile(Path(__file__).with_name("ReadAuditState.java"), source)
            shutil.copyfile(jar, driver)
            source.chmod(0o444)
            driver.chmod(0o444)
            trigger = temporary / "AuditIdentityTrace.java"
            shutil.copyfile(Path(__file__).with_name("AuditIdentityTrace.java"), trigger)
            subprocess.run(["javac", "-proc:none", "-cp", str(driver), "-d", str(temporary), str(trigger)],
                           check=True, capture_output=True, timeout=30)
            identity = (
                {"user": 65534, "group": 65534, "extra_groups": []}
                if os.geteuid() == 0
                else {}
            )
            result = subprocess.run(
                [
                    "java",
                    "-XX:-UsePerfData",
                    "-XX:-UseContainerSupport",
                    "-XX:ActiveProcessorCount=2",
                    "-Djava.io.tmpdir=" + str(temporary),
                    "--class-path",
                    str(driver) + os.pathsep + str(temporary),
                    str(source),
                    case["database"],
                ],
                capture_output=True,
                text=True,
                timeout=30,
                **identity,
            )
            if result.returncode:
                return None
            rows = []
            for line in result.stdout.splitlines():
                values = line.split("\t")
                if len(values) != 5:
                    return None
                decoded = [
                    (
                        None
                        if value == "NULL"
                        else base64.b64decode(
                            value.removeprefix("B64:"), validate=True
                        ).decode()
                    )
                    for value in values
                ]
                rows.append(
                    dict(
                        zip(("id", "title", "status", "tenantId", "createdBy"), decoded)
                    )
                )
            for row in rows:
                row["id"] = int(row["id"])
            case["stored_state"] = rows
            return rows
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
