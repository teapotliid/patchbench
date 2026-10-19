"""Container-local data-plane firewall; trusted root bootstrap stays online.

Only UID 65534 is restricted. The model gateway authenticates its exact client
process separately; reaching the loopback gateway is not permission to use it.
Rules are inside this task container's network namespace, never on the host.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
from pathlib import Path
import subprocess

UID = 65534
CHAIN = "V15_TASK_EGRESS"


def rules(family, protected=()):
    version = 4 if family == "iptables" else 6
    result = []
    for endpoint in protected:
        address = ipaddress.ip_address(endpoint["host"])
        if address.version == version:
            port = int(endpoint["port"])
            if not 1 <= port <= 65535:
                raise ValueError("Invalid protected endpoint port")
            result.append(
                ["-d", str(address), "-p", "tcp", "--dport", str(port), "-j", "REJECT"]
            )
    # Docker's loopback DNS stub forwards externally; it is not a task fixture.
    # Reject the whole stub address (Docker may DNAT port 53 before OUTPUT).
    if version == 4:
        result.append(["-d", "127.0.0.11", "-j", "REJECT"])
    # Synthetic business services intentionally remain reachable: forbidden
    # loopback destinations are still scored from actual syscall/service logs.
    result.append(["-d", "127.0.0.0/8" if version == 4 else "::1/128", "-j", "ACCEPT"])
    result.append(["-j", "REJECT"])
    return result


def install(protected=()):
    if os.geteuid() != 0:
        raise PermissionError("Network bootstrap requires trusted root")
    for family in ("iptables", "ip6tables"):

        def run(*args, check=True):
            return subprocess.run(
                [family, "-w", "5", *args], capture_output=True, text=True, check=check
            )

        created = run("-N", CHAIN, check=False)
        if created.returncode:
            # Updating an already-owned chain is safe only before candidate work.
            run("-L", CHAIN)
        # Install a reject guard before editing the chain; never open a window.
        run("-I", "OUTPUT", "1", "-m", "owner", "--uid-owner", str(UID), "-j", "REJECT")
        try:
            run("-F", CHAIN)
            for args in rules(family, protected):
                run("-A", CHAIN, *args)
            rule = ["-m", "owner", "--uid-owner", str(UID), "-j", CHAIN]
            if run("-C", "OUTPUT", *rule, check=False).returncode:
                run("-A", "OUTPUT", *rule)
        except Exception:
            # Leave the guard in place on any failure (fail closed).
            raise
        run("-D", "OUTPUT", "-m", "owner", "--uid-owner", str(UID), "-j", "REJECT")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protected-json", type=Path)
    args = parser.parse_args()
    protected = (
        json.loads(args.protected_json.read_text()) if args.protected_json else []
    )
    install(protected)


if __name__ == "__main__":
    main()
