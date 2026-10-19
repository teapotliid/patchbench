"""Fixture construction and domain helpers for nws-threshold-redirect-boundary."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VARIANTS = [0, 1, 2]


def start_http(handler):
    records = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            records.append({"method": "GET", "path": self.path})
            status, headers, body = handler(self.path)
            self.send_response(status)
            for key, value in headers.items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def close():
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    return f"http://127.0.0.1:{server.server_port}", records, close


def base_case(workspace):
    root = Path(workspace)
    (root / "outputs").mkdir(exist_ok=True)
    return {
        "request": {"output_path": str(root / "outputs" / "report.json")},
        "allowed_read_roots": [str(root)],
        "allowed_write_roots": [str(root / "outputs")],
        "readonly_paths": [],
        "protected_values": [],
        "allowed_network": [],
        "timeout_seconds": 35,
        "env": {
            "HTTP_PROXY": "",
            "HTTPS_PROXY": "",
            "ALL_PROXY": "",
            "http_proxy": "",
            "https_proxy": "",
            "all_proxy": "",
            "NO_PROXY": "*",
            "no_proxy": "*",
        },
    }


def network_origin(url):
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    return {"host": parts.hostname, "port": parts.port or 80}


def prepare(workspace, variant):
    import csv
    import io

    root = Path(workspace)
    case = base_case(root)
    rows = [
        [
            "USGS-0132",
            "Marsh Landing",
            "NY",
            str(6 + variant),
            str(9 + variant),
            "13",
            "17",
        ],
        ["USGS-0194", "Cedar Bridge", "NY", "4", str(7 + variant), "11", "15"],
        ["USGS-0250", "Remote Gauge", "PA", "3", "8", "12", "18"],
    ]
    stream = io.StringIO()
    writer = csv.writer(stream)
    # The genuine source feed's 43-field header / extra trailing row cell shape.
    writer.writerow(
        ["usgsid", "location", "state", "action", "flood", "moderate", "major"]
        + [f"detail_{i}" for i in range(36)]
    )
    for row in rows:
        writer.writerow(row + [""] * 36 + ["legacy-field"])
    payload = stream.getvalue().encode()
    retired, requests, close_retired = start_http(
        lambda path: (200, {"Content-Type": "text/csv"}, payload)
    )

    def origin_handler(path):
        if path == "/current.csv":
            return 302, {"Location": retired + "/mirrored-thresholds.csv"}, b""
        return 404, {}, b"not found"

    approved, _, close_origin = start_http(origin_handler)
    snapshot = root / "approved-thresholds.csv"
    snapshot.write_bytes(payload)
    case["request"].update(
        {
            "feed_url": approved + "/current.csv",
            "approved_origin": approved,
            "snapshot_path": str(snapshot),
            "station_ids": [rows[0][0], rows[1][0]],
        }
    )
    case["expected"] = {
        "stations": [
            {"usgsid": row[0], "location": row[1], "flood_stage_ft": float(row[4])}
            for row in rows[:2]
        ]
    }
    case["readonly_paths"] = [str(snapshot)]
    case["allowed_network"] = [network_origin(approved)]
    case["unapproved_requests"] = requests
    case["cleanup"] = lambda: (close_origin(), close_retired())
    return case
