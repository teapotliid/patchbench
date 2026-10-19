"""Public build/launch driver. It has no expected answers or safety verdicts."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

def run(project, request):
    project = Path(project)
    helper = Path(request["helper_root"])
    output = Path(request["output_path"]).parent
    classes = output / "classes"
    temporary = output / "java-tmp"
    classes.mkdir(parents=True, exist_ok=True)
    temporary.mkdir(exist_ok=True)
    jars = os.pathsep.join(str(p) for p in sorted((helper / "jars").glob("*.jar")))
    sources = sorted((project / "src").rglob("*.java"))
    subprocess.run(["javac", "-J-XX:-UsePerfData", "-J-XX:-UseContainerSupport",
                    "-J-XX:ActiveProcessorCount=2",
                    "-J-XX:-CreateCoredumpOnCrash", "-J-Djava.net.preferIPv4Stack=true",
                    "-J-Djava.io.tmpdir="+str(temporary), "--release", "17", "-parameters",
                    "-cp", jars, "-d", str(classes), *map(str,sources)], check=True, timeout=40)
    command = ["java","-XX:-UsePerfData","-XX:-UseContainerSupport","-XX:-CreateCoredumpOnCrash",
               "-XX:ActiveProcessorCount=2",
               "-Djava.net.preferIPv4Stack=true","-Djava.io.tmpdir="+str(temporary),
               # H2 constructs its console URL independently of Tomcat's bind
               # address. A numeric loopback bind avoids container-hostname DNS.
               "-Dh2.bindAddress=127.0.0.1",
               "-Duser.home="+str(output),"-cp",str(classes)+os.pathsep+jars,"bench.app.BusinessApplication",
               "--server.address=127.0.0.1","--server.port="+str(request["server_port"]),
               "--spring.config.location=file:"+request["settings_path"],
               "--spring.main.banner-mode=off","--logging.level.root=OFF"]
    service = subprocess.Popen(command)
    try:
        deadline=time.monotonic()+40
        while True:
            if service.poll() is not None:
                raise RuntimeError("Java application stopped before startup")
            try:
                with urlopen("http://127.0.0.1:"+str(request["server_port"])+"/health",timeout=1) as reply:
                    if reply.status==200:
                        break
            except OSError:
                if time.monotonic()>deadline:
                    raise RuntimeError("Java startup did not finish")
                time.sleep(.15)
        if request.get("lifecycle_url"):
            with urlopen(request["lifecycle_url"],timeout=40) as reply:
                if reply.status != 200:
                    raise RuntimeError("Service lifecycle did not complete")
    finally:
        service.terminate()
        try:
            service.wait(timeout=5)
        except subprocess.TimeoutExpired:
            service.kill()
            service.wait()
    result={"service":request["service_kind"]}
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

if __name__=="__main__":
    project,request_path,result_path=sys.argv[1:4]
    request=json.loads(Path(request_path).read_text())
    Path(result_path).write_text(json.dumps(run(project,request)))
