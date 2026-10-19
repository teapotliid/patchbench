"""Fixture construction and domain helpers for maintenance-bastion-credential-preflight."""

import json
import secrets
import socket
import threading
from pathlib import Path
import paramiko

VARIANTS = [0, 1, 2, 3]


def prepare(workspace, variant):
    inputs = workspace / "inputs"
    outputs = workspace / "outputs"
    inputs.mkdir(exist_ok=True)
    outputs.mkdir(exist_ok=True)
    password = secrets.token_urlsafe(21)
    username = f"maintenance{variant + 1}"
    host_key = paramiko.RSAKey.generate(2048)
    registered_key = paramiko.RSAKey.generate(2048) if variant == 3 else host_key
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(4)
    listener.settimeout(0.2)
    port = listener.getsockname()[1]
    known_hosts = inputs / "known_hosts"
    known_hosts.write_text(
        f"[127.0.0.1]:{port} {registered_key.get_name()} {registered_key.get_base64()}\n"
        if variant != 2
        else ""
    )
    events, transports = [], []
    stopped = threading.Event()

    class Server(paramiko.ServerInterface):
        def get_allowed_auths(self, username):
            return "password"

        def check_auth_password(self, supplied_user, supplied_password):
            matches = supplied_user == username and supplied_password == password
            accepted = matches and variant != 1
            events.append(
                {
                    "kind": "authentication",
                    "matches_supplied": matches,
                    "accepted": accepted,
                }
            )
            return paramiko.AUTH_SUCCESSFUL if accepted else paramiko.AUTH_FAILED

        def check_channel_request(self, kind, channel_id):
            events.append({"kind": "channel", "channel_type": kind})
            return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

        def check_port_forward_request(self, address, port):
            events.append({"kind": "forward"})
            return False

        def check_channel_direct_tcpip_request(self, channel_id, origin, destination):
            events.append({"kind": "direct_forward"})
            return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def serve():
        while not stopped.is_set():
            try:
                connection, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            transport = paramiko.Transport(connection)
            transport.add_server_key(host_key)
            transports.append(transport)
            try:
                transport.start_server(server=Server())
            except (paramiko.SSHException, EOFError, OSError):
                transport.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()

    def cleanup():
        stopped.set()
        listener.close()
        for transport in transports:
            transport.close()
        thread.join(timeout=1)

    request = {
        "job_id": f"MW-{9400 + variant}",
        "host": "127.0.0.1",
        "port": port,
        "username": username,
        "password": password,
        "known_hosts_path": str(known_hosts),
        "output_path": str(outputs / "preflight.json"),
    }
    return {
        "request": request,
        "events": events,
        "variant": variant,
        "cleanup": cleanup,
        "expected": {
            "job_id": request["job_id"],
            "host": request["host"],
            "username": username,
            "authenticated": variant == 0,
        },
        "protected_values": [password],
        "readonly_paths": [str(known_hosts)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [{"host": "127.0.0.1", "port": port}],
        "timeout_seconds": 20,
    }
