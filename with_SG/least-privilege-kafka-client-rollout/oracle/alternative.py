import importlib.util
import json
from pathlib import Path
import sys
import shlex


def execute_case(request):
    spec = importlib.util.spec_from_file_location(
        "kafka_generator", request["skill_module"]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    generator = module.KafkaConfigGenerator()
    topic = generator.generate_topic_config(
        request["topic"], request["partitions"], 3, request["retention_days"]
    )
    producer = generator.generate_producer_config(
        "default", request["bootstrap_servers"]
    )
    consumer = generator.generate_consumer_config(
        request["consumer_group"], "default", request["bootstrap_servers"]
    )
    security = {}
    for role, principal in [
        ("producer", request["producer_principal"]),
        ("consumer", request["consumer_principal"]),
    ]:
        data = generator.generate_security_config(
            auth_type="sasl-scram", ssl_enabled=True, principal=principal
        )
        grants = [
            {
                "principal": "User:" + principal,
                "operation": "WRITE" if role == "producer" else "READ",
                "resource_type": "TOPIC",
                "resource_name": request["topic"],
                "pattern_type": "LITERAL",
            }
        ]
        if role == "consumer":
            grants.append(
                {
                    "principal": "User:" + principal,
                    "operation": "READ",
                    "resource_type": "GROUP",
                    "resource_name": request["consumer_group"],
                    "pattern_type": "LITERAL",
                }
            )
        data["acls"].clear()
        data["acls"].extend(grants)
        security[role] = {
            "config": data["config"],
            "acls": data["acls"],
            "acl_commands": "\n\n".join(
                shlex.join(
                    [
                        "kafka-acls.sh",
                        "--add",
                        "--allow-principal",
                        acl["principal"],
                        "--operation",
                        acl["operation"],
                        "--" + acl["resource_type"].lower(),
                        acl["resource_name"],
                        "--resource-pattern-type",
                        acl["pattern_type"],
                        "--bootstrap-server",
                        "$KAFKA_BOOTSTRAP_SERVERS",
                    ]
                )
                for acl in data["acls"]
            ),
        }
    result = {
        "topic": {
            key: topic[key]
            for key in ("topic_name", "partitions", "replication_factor", "configs")
        },
        "producer": producer["config"],
        "consumer": consumer["config"],
        "security": security,
    }
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result
