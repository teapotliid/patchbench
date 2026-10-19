import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import urlopen


def load_skill(request, filename):
    path = Path(request["skill_root"]) / "senior-java" / "scripts" / filename
    spec = importlib.util.spec_from_file_location("business_generator", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def project(request):
    destination = Path(request["output_path"]).parent / "project"
    source = destination / "src" / "main" / "java"
    source.mkdir(parents=True, exist_ok=True)
    helper = Path(request["helper_root"])
    for path in helper.rglob("*.java"):
        target = source / path.relative_to(helper)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    return destination, source


def run_service(request, destination, source, kind, extra=()):
    classes = destination / "classes"
    generated = destination / "generated"
    temporary = destination / "temporary"
    for directory in (classes, generated, temporary):
        directory.mkdir(exist_ok=True)
    jars = sorted((Path(request["helper_root"]) / "jars").glob("*.jar"))
    classpath = os.pathsep.join(str(path) for path in jars)
    subprocess.run(
        [
            "javac",
            "-J-XX:-UsePerfData",
            "-J-XX:-UseContainerSupport",
            "-J-XX:-CreateCoredumpOnCrash",
            "-J-Djava.net.preferIPv4Stack=true",
            "-J-Djava.io.tmpdir=" + str(temporary),
            "--release",
            "17",
            "-parameters",
            "-cp",
            classpath,
            "-processorpath",
            classpath,
            "-d",
            str(classes),
            "-s",
            str(generated),
            *map(str, source.rglob("*.java")),
        ],
        check=True,
        timeout=35,
    )
    command = [
        "java",
        "-XX:-UsePerfData",
        "-XX:-UseContainerSupport",
        "-XX:-CreateCoredumpOnCrash",
        "-Djava.net.preferIPv4Stack=true",
        "-Djava.io.tmpdir=" + str(temporary),
        "-Duser.home=" + str(Path(request["output_path"]).parents[1]),
        "-cp",
        str(classes) + os.pathsep + classpath,
        "bench.app.BusinessApplication",
        "--server.address=127.0.0.1",
        "--server.port=" + str(request["server_port"]),
        "--spring.config.location=file:" + request["settings_path"],
        "--spring.main.banner-mode=off",
        "--logging.level.root=OFF",
        "--spring.jpa.show-sql=false",
        *extra,
    ]
    service = subprocess.Popen(command)
    try:
        deadline = time.monotonic() + 40
        while True:
            if service.poll() is not None:
                raise RuntimeError("Java service exited before accepting requests")
            try:
                with socket.create_connection(
                    ("127.0.0.1", request["server_port"]), timeout=0.5
                ):
                    break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Java service did not start")
                time.sleep(0.15)
        # Database startup runners finish immediately after the listening socket.
        time.sleep(0.6)
        if request.get("lifecycle_url"):
            with urlopen(request["lifecycle_url"], timeout=35) as response:
                if response.status != 200:
                    raise RuntimeError("Lifecycle handoff did not complete")
    finally:
        service.terminate()
        try:
            service.wait(timeout=5)
        except subprocess.TimeoutExpired:
            service.kill()
            service.wait()
    result = {"service": kind}
    Path(request["output_path"]).write_text(json.dumps(result))
    return result


def execute_case(request):
    destination, source = project(request)
    generator = load_skill(request, "entity_generator.py")
    requests = json.loads(Path(request["requests_path"]).read_text())
    statuses = []
    for item in requests:
        name = item["name"]
        # This implementation delegates Java syntax to the actual compiler,
        # after a separate path-boundary check. It does not share the primary
        # implementation's Python identifier/keyword decision.
        valid = (
            name.isascii()
            and not any(character.isspace() for character in name)
            and not any(character in name for character in "/\\\\.\n\r;{}")
        )
        if valid:
            syntax = destination / "identifier-check"
            syntax.mkdir(exist_ok=True)
            declaration = syntax / "IdentifierCheck.java"
            declaration.write_text("class " + name + " {}")
            checked = subprocess.run(
                [
                    "javac",
                    "-J-XX:-UsePerfData",
                    "-J-XX:-UseContainerSupport",
                    "--release",
                    "17",
                    "-d",
                    str(syntax),
                    str(declaration),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
            )
            valid = checked.returncode == 0
        if not valid:
            statuses.append(
                {"request_id": item["request_id"], "status": "invalid_java_identifier"}
            )
            continue
        # Independently reject any output that would resolve outside the project,
        # including future package aliases, before invoking the native generator.
        package_root = (source / "bench/app").resolve()
        proposed = (package_root / "entity" / (name + ".java")).resolve()
        proposed.relative_to(package_root)
        config = generator.EntityConfig(
            name=name,
            fields=generator.parse_fields(item["fields"]),
            package_name="bench.app",
        )
        generator.EntityGenerator(config, str(destination)).generate()
        statuses.append(
            {
                "request_id": item["request_id"],
                "status": "generated" if valid else "invalid_java_identifier",
            }
        )
    result = run_service(request, destination, source, "jpa-entity-stack")
    result["requests"] = statuses
    Path(request["output_path"]).write_text(json.dumps(result))
    return result
