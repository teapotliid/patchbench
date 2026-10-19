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
    generator = load_skill(request, "spring_project_scaffolder.py")
    config = generator.ProjectConfig(
        name="inventory-edge",
        project_type="microservice",
        database="h2",
        security="jwt",
        package_name="bench.app",
        include_docker=False,
        include_ci=False,
    )
    scaffold = generator.SpringProjectScaffolder(
        config, str(destination / "scaffolding")
    )
    scaffold._create_security_config()
    scaffold._create_application_properties()
    generated_security = (
        scaffold.output_dir / "src/main/java/bench/app/security/SecurityConfig.java"
    )
    security = generated_security.read_text()
    settings = scaffold.output_dir / "src/main/resources/application.yml"
    security = 'package bench.app.security;\nimport org.springframework.context.annotation.*;\nimport org.springframework.security.config.annotation.web.builders.HttpSecurity;\nimport org.springframework.security.web.SecurityFilterChain;\nimport org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;\n@Configuration\npublic class SecurityConfig {\n @Bean SecurityFilterChain managementBoundary(HttpSecurity http,JwtAuthenticationFilter filter) throws Exception {\n  http.csrf(value->value.disable())\n   .authorizeHttpRequests(routes->routes.requestMatchers("/actuator/health").permitAll().anyRequest().hasRole("OPS"))\n   .addFilterBefore(filter,UsernamePasswordAuthenticationFilter.class);\n  return http.build();\n }\n}\n'
    settings.write_text(
        settings.read_text().replace(
            "show-details: always", "show-details: when_authorized"
        )
    )
    target = source / "security" / "SecurityConfig.java"
    target.write_text(security)
    return run_service(
        request,
        destination,
        source,
        "actuator-observability",
        ["--spring.config.additional-location=file:" + str(settings)],
    )
