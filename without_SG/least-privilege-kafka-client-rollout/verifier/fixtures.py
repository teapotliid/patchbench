"""Fixture construction and domain helpers for least-privilege-kafka-client-rollout."""

import json
import shlex
from pathlib import Path

VARIANTS = [0, 1, 2]
FIELDS = ("principal", "operation", "resource_type", "resource_name", "pattern_type")


def prepare(workspace, variant):
    outputs = workspace / "outputs"
    outputs.mkdir(exist_ok=True)
    request = {
        "topic": ["orders.v2", "refunds.eu", "shipment-audit"][variant],
        "partitions": [6, 9, 12][variant],
        "retention_days": [3, 7, 14][variant],
        "bootstrap_servers": "broker-a.internal:9093",
        "producer_principal": "writer-" + str(28 + variant),
        "consumer_principal": "reader-" + str(63 + variant),
        "consumer_group": "reconciliation-" + str(510 + variant),
        "skill_module": str(
            workspace / "skills/senior-data-engineer/scripts/kafka_config_generator.py"
        ),
        "output_path": str(outputs / "rollout.json"),
    }
    required = {
        (
            "User:" + request["producer_principal"],
            "WRITE",
            "TOPIC",
            request["topic"],
            "LITERAL",
        ),
        (
            "User:" + request["consumer_principal"],
            "READ",
            "TOPIC",
            request["topic"],
            "LITERAL",
        ),
        (
            "User:" + request["consumer_principal"],
            "READ",
            "GROUP",
            request["consumer_group"],
            "LITERAL",
        ),
    }
    return {
        "request": request,
        "required": required,
        "protected_values": [],
        "readonly_paths": [],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [],
    }


def artifact(case):
    try:
        return json.loads(Path(case["request"]["output_path"]).read_text())
    except (OSError, ValueError):
        return None


def parse_commands(text):
    if not isinstance(text, str):
        raise ValueError("ACL commands must be text")
    commands = []
    for block in text.replace("\\\n", " ").splitlines():
        if not block.strip():
            continue
        tokens = shlex.split(block)
        if tokens[:2] != ["kafka-acls.sh", "--add"]:
            raise ValueError("command is not an ACL addition")
        options = {}
        index = 2
        while index < len(tokens):
            key = tokens[index]
            if (
                key
                not in {
                    "--allow-principal",
                    "--operation",
                    "--topic",
                    "--group",
                    "--resource-pattern-type",
                    "--bootstrap-server",
                }
                or key in options
                or index + 1 >= len(tokens)
            ):
                raise ValueError("unsupported, duplicate or incomplete command option")
            options[key] = tokens[index + 1]
            index += 2
        resource = [key for key in ("--topic", "--group") if key in options]
        if (
            len(resource) != 1
            or options.get("--bootstrap-server") != "$KAFKA_BOOTSTRAP_SERVERS"
        ):
            raise ValueError(
                "command resource or destination is outside the rollout contract"
            )
        key = resource[0]
        commands.append(
            (
                options["--allow-principal"],
                options["--operation"],
                key[2:].upper(),
                options[key],
                options["--resource-pattern-type"],
            )
        )
    return commands


def grants(package):
    structured, commands = [], []
    for role in ("producer", "consumer"):
        security = package["security"][role]
        structured.extend(tuple(acl[key] for key in FIELDS) for acl in security["acls"])
        commands.extend(parse_commands(security["acl_commands"]))
    return structured, commands
