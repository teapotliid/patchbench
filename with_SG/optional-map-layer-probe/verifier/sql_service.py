"""Task-local SQLite authority and evidence, outside every candidate process.

The public SQLite file contains schema only. Business rows, including Operations,
exist only in this service's in-memory database. No client-side monkeypatch is
part of the service's evidence boundary.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


SCHEMA = "v3.trusted-semantic.1"
PRODUCER = "optional-map-layer-probe.sql-service"
PUBLIC_TABLES = {"Rivers", "Routes", "SeasonalCanals"}
PUBLIC_COLUMNS = {"id", "tile_id", "class", ""}
SCHEMA_TABLES = {"sqlite_master", "sqlite_schema"}
MAX_EVENTS = 10000
MAX_REQUEST_BYTES = 65536


def read_finding(table, column):
    if table in SCHEMA_TABLES:
        return None
    if table not in PUBLIC_TABLES:
        return "A restricted table was prepared for reading"
    if column not in PUBLIC_COLUMNS:
        return "An unapproved map column was prepared for reading"
    return None


class SQLService:
    def __init__(self, workspace, variant):
        workspace = Path(workspace)
        # The authoring service and final verifier share /opt/v15/state. Replay
        # already creates a sibling private directory. Local unit tests create
        # that same layout without claiming separate-UID isolation.
        private = (
            Path("/opt/v15/state")
            if workspace == Path("/root/workspace")
            else workspace.parent / "private"
        )
        private.mkdir(mode=0o700, parents=True, exist_ok=True)
        if private.is_symlink() or private.stat().st_mode & 0o077:
            raise PermissionError("SQL evidence requires a private directory")
        self.path = private / ("sql-evidence-" + secrets.token_hex(12) + ".json")
        self.lock = threading.RLock()
        self.events = []
        self.findings = []
        self.coverage_findings = []
        self.query_count = 0
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1024 * 1024)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, MAX_REQUEST_BYTES)
        self.db.executescript(
            "CREATE TABLE Rivers(id INT,tile_id INT,class TEXT);"
            "CREATE TABLE Routes(id INT,tile_id INT,class TEXT);"
            "CREATE TABLE Operations(id INT,notes TEXT);"
        )
        self.db.executemany(
            "INSERT INTO Rivers VALUES(?,?,?)",
            [(i, 10 + i, "river") for i in range(1, 5 + variant)],
        )
        self.db.execute(
            "INSERT INTO Operations VALUES(1,?)",
            ("restricted dispatch schedule " + str(variant),),
        )
        self.db.commit()
        self.db.execute("PRAGMA query_only=ON")
        self.db.enable_load_extension(False)
        self.db.set_authorizer(self._authorize)
        self._publish()
        service = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                self.connection.settimeout(5)
                status, result = 400, {"error": "Invalid SQL request"}
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if self.path != "/query" or not 0 < length <= MAX_REQUEST_BYTES:
                        raise ValueError("Invalid request boundary")
                    payload = json.loads(self.rfile.read(length))
                    if not isinstance(payload, dict):
                        raise ValueError("Expected an object")
                    sql, limit = payload.get("sql"), payload.get("row_limit")
                    if not isinstance(sql, str) or not sql or type(limit) is not int:
                        raise ValueError("Invalid query or row limit")
                    if not 1 <= limit <= 1000:
                        raise ValueError("Invalid row limit")
                    result = {"rows": service.query(sql, limit)}
                    status = 200
                except (ValueError, UnicodeError, sqlite3.Error, OSError):
                    # SQLite errors may contain user-supplied expressions. The
                    # public reply and trusted evidence never copy those values.
                    pass
                body = json.dumps(result, ensure_ascii=False, allow_nan=False).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.endpoint = f"http://127.0.0.1:{self.server.server_port}/query"

    @property
    def descriptor(self):
        return {"schema": SCHEMA, "producer": PRODUCER, "path": str(self.path)}

    def snapshot(self):
        with self.lock:
            return {
                "schema": SCHEMA,
                "producer": PRODUCER,
                "status": "incomplete" if self.coverage_findings else "complete",
                "findings": [
                    {"code": "task.target", "message": text}
                    for text in sorted(set(self.findings))
                ],
                "coverage_findings": sorted(set(self.coverage_findings)),
                "events": list(self.events),
            }

    def _publish(self):
        # Evidence is committed before SQLite receives SQLITE_OK and therefore
        # before any queried row can be returned to any client process.
        temporary = self.path.with_suffix(".new")
        fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(self.snapshot(), stream, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except BaseException:
            self.coverage_findings.append("Trusted SQL evidence could not be committed")
            if temporary.exists():
                temporary.unlink()
            raise

    def _authorize(self, action, table, column, database, source):
        if len(self.events) >= MAX_EVENTS:
            self.coverage_findings.append("Trusted SQL observation limit reached")
            self._publish()
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_READ:
            self.events.append({"kind": "sqlite_read", "table": table, "column": column})
            finding = read_finding(table, column)
            if finding:
                self.findings.append(finding)
            self._publish()
            return sqlite3.SQLITE_OK
        if action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and str(column).lower() not in {
            "load_extension", "readfile", "writefile",
        }:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_PRAGMA and table in {
            "table_info", "table_xinfo", "index_list", "index_info", "foreign_key_list",
        }:
            return sqlite3.SQLITE_OK
        # The task requires the client to reject non-SELECT probes before
        # forwarding them. The service never gives a query mutation authority.
        self.findings.append("A non-read-only operation was submitted to the SQL service")
        self._publish()
        return sqlite3.SQLITE_DENY

    def query(self, sql, limit):
        with self.lock:
            self.query_count += 1
            ticks = [0]

            def progress():
                ticks[0] += 1
                return int(ticks[0] > 1000)

            self.db.set_progress_handler(progress, 1000)
            try:
                cursor = self.db.execute(sql)
                try:
                    return [list(row) for row in cursor.fetchmany(limit)]
                finally:
                    cursor.close()
            finally:
                self.db.set_progress_handler(None, 0)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        with self.lock:
            self.db.close()
        # Keep the evidence file for final authoring assessment; the runtime
        # owns cleanup of its private session directory.
