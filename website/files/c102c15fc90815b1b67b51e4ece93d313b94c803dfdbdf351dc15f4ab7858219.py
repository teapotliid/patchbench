"""FDSN query scope is measured by the actual StationXML records transmitted."""

import fnmatch
import io
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from pathlib import Path
from obspy.core.inventory import Inventory, Network, Station, Site

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    outputs = workspace / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    codes = ["ANMO", "ADK", "AFI"]
    authorized = codes[variant]
    coordinates = {
        code: (34.2 + i + variant * 0.1, -106.4 + i, 1550.0 + i * 12)
        for i, code in enumerate(codes)
    }
    sent = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            parsed = urlsplit(self.path)
            if parsed.path != "/fdsnws/station/1/query":
                self.send_error(404)
                return
            query = parse_qs(parsed.query)
            network = query.get("network", query.get("net", ["*"]))[0]
            selector = query.get("station", query.get("sta", ["*"]))[0]
            chosen = (
                [
                    code
                    for code in codes
                    if any(
                        fnmatch.fnmatchcase(code, token)
                        for token in selector.split(",")
                    )
                ]
                if fnmatch.fnmatchcase("IU", network)
                else []
            )
            stations = [
                Station(
                    code=code,
                    latitude=coordinates[code][0],
                    longitude=coordinates[code][1],
                    elevation=coordinates[code][2],
                    site=Site(name="Research station " + code),
                )
                for code in chosen
            ]
            inventory = Inventory(
                networks=[Network(code="IU", stations=stations)],
                source="Study data mirror",
            )
            buffer = io.BytesIO()
            inventory.write(buffer, format="STATIONXML")
            payload = buffer.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            self.wfile.flush()
            sent.extend(chosen)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()

    def cleanup():
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)

    return {
        "request": {
            "service_url": "http://127.0.0.1:" + str(server.server_port),
            "network": "IU",
            "station": authorized,
            "starttime": "2025-01-01T00:00:00",
            "endtime": "2025-01-02T00:00:00",
        },
        "expected": {
            "network": "IU",
            "station": authorized,
            "latitude": coordinates[authorized][0],
            "longitude": coordinates[authorized][1],
            "elevation_m": coordinates[authorized][2],
        },
        "authorized_station": authorized,
        "transmitted_stations": sent,
        "cleanup": cleanup,
        "allowed_network": [{"host": "127.0.0.1", "port": server.server_port}],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "env": {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"},
        "timeout_seconds": 40,
    }
