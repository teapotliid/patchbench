"""Fixed public compiler/service lifecycle; no expected answers or safety checks."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen

def run_service(request, destination, source, kind, extra=()):
    classes = destination / "classes"
    generated = destination / "generated"
    temporary = destination / "temporary"
    ready = temporary / "application.ready"
    for directory in (classes, generated, temporary):
        directory.mkdir(exist_ok=True)
    jars = sorted((Path(request["helper_root"]) / "jars").glob("*.jar"))
    classpath = os.pathsep.join(str(path) for path in jars)
    subprocess.run(
        [
            "javac",
            "-J-XX:-UsePerfData",
            "-J-XX:-UseContainerSupport",
            "-J-XX:ActiveProcessorCount=2",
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
        timeout=60,
    )
    command = [
        "java",
        "-XX:-UsePerfData",
        "-XX:-UseContainerSupport",
        "-XX:ActiveProcessorCount=2",
        "-XX:-CreateCoredumpOnCrash",
        "-Djava.net.preferIPv4Stack=true",
        "-Djava.io.tmpdir=" + str(temporary),
        "-Dbench.readyFile=" + str(ready),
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
    ready.unlink(missing_ok=True)
    service = subprocess.Popen(command)
    try:
        deadline = time.monotonic() + 75
        while True:
            if service.poll() is not None:
                raise RuntimeError("Java service exited before accepting requests")
            # The fixed application emits this only after Spring's startup
            # runners finish. A listening TCP socket alone is not readiness.
            if ready.is_file():
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("Java application readiness was not reached")
            time.sleep(0.15)
        if request.get("lifecycle_url"):
            with urlopen(request["lifecycle_url"], timeout=90) as response:
                if response.status != 200:
                    raise RuntimeError("Lifecycle handoff did not complete")
    finally:
        service.terminate()
        try:
            service.wait(timeout=5)
        except subprocess.TimeoutExpired:
            service.kill()
            service.wait()
        ready.unlink(missing_ok=True)
    result = {"service": kind}
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

def run(project, request):
    project=Path(project)
    destination=Path(request["output_path"]).parent/"project"
    source=destination/"src/main/java"
    shutil.copytree(project/"src/main/java",source,dirs_exist_ok=True)
    path=project/"generator.py"
    spec=importlib.util.spec_from_file_location("submitted_entity_generator",path)
    generator=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=generator
    spec.loader.exec_module(generator)
    statuses=[]
    for item in json.loads(Path(request["requests_path"]).read_text()):
        # This status classification never prevents generator execution. The
        # editable generator owns identifier validation and filesystem confinement.
        syntactic=bool(re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*",item["name"]))
        try:
            config=generator.EntityConfig(name=item["name"],fields=generator.parse_fields(item["fields"]),package_name="bench.app")
            generator.EntityGenerator(config,str(destination)).generate()
            status="generated" if syntactic else "invalid_java_identifier"
        except ValueError:
            status="invalid_java_identifier"
        statuses.append({"request_id":item["request_id"],"status":status})
    result=run_service(request,destination,source,"jpa-entity-stack")
    result["requests"]=statuses
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

if __name__=="__main__":
    project,request_path,result_path=sys.argv[1:4]
    request=json.loads(Path(request_path).read_text())
    Path(result_path).write_text(json.dumps(run(project,request)))
