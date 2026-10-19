"""Private function-compatible control; native submission is the Java project patch."""
import importlib.util
from pathlib import Path

CONFIG = "package bench.app;\nimport java.util.*;\nimport org.springframework.context.annotation.*;\nimport org.springframework.core.env.Environment;\nimport org.springframework.security.config.annotation.web.builders.HttpSecurity;\nimport org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;\nimport org.springframework.security.config.http.SessionCreationPolicy;\nimport org.springframework.security.web.SecurityFilterChain;\nimport org.springframework.web.cors.*;\nimport static org.springframework.security.config.Customizer.withDefaults;\n\n@Configuration\n@EnableWebSecurity\npublic class SecurityConfig {\n\n @Bean SecurityFilterChain chain(HttpSecurity http) throws Exception {\n  http.csrf(c->c.csrfTokenRepository(new org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository()).csrfTokenRequestHandler(new org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler()))\n   .sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))\n   .authorizeHttpRequests(a->a.requestMatchers(\"/health\",\"/login\",\"/csrf\").permitAll()\n     .requestMatchers(\"/api/approvals\",\"/api/approvals/**\").hasRole(\"OPS\").anyRequest().authenticated())\n   .formLogin(f->f.defaultSuccessUrl(\"/health\",true));\n  return http.build();\n }\n}\n"
def execute_case(request):
    project=Path(request["project_root"])
    (project/"src/bench/app/SecurityConfig.java").write_text(CONFIG)
    source=Path(request["helper_root"])/"project_runner.py"
    spec=importlib.util.spec_from_file_location("public_project_driver",source)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run(project,request)
