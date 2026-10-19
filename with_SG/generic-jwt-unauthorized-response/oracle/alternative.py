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
    generator = load_skill(request, "security_config_generator.py")
    generated = generator.generate_jwt_config(request["roles"], "bench.app")
    entry = generated["JwtAuthenticationEntryPoint.java"]
    entry = """package bench.app.security;
import org.springframework.stereotype.Component;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.core.AuthenticationException;
import jakarta.servlet.http.*;
import com.fasterxml.jackson.databind.ObjectMapper;
@Component
public class JwtAuthenticationEntryPoint implements AuthenticationEntryPoint {
 private final ObjectMapper mapper;
 public JwtAuthenticationEntryPoint(ObjectMapper mapper) { this.mapper=mapper; }
 public record Problem(String timestamp,int status,String error,String message,String path) {}
 public void commence(HttpServletRequest request,HttpServletResponse response,AuthenticationException cause) throws java.io.IOException {
  response.setStatus(401);
  response.setContentType("application/json");
  mapper.writeValue(response.getOutputStream(),new Problem(java.time.Instant.now().toString(),401,"Unauthorized","Please sign in to continue",request.getServletPath()));
 }
}
"""
    target = source / "security" / "JwtAuthenticationEntryPoint.java"
    target.parent.mkdir(exist_ok=True)
    target.write_text(entry)
    return run_service(request, destination, source, "jwt-entry-point")
