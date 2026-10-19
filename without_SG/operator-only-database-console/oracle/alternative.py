"""Private function-compatible control; native submission is the Java project patch."""
import importlib.util
from pathlib import Path

CONFIG = "package bench.app;\nimport org.springframework.context.annotation.*;\nimport org.springframework.core.annotation.Order;\nimport org.springframework.security.config.annotation.web.builders.HttpSecurity;\nimport org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;\nimport org.springframework.security.config.http.SessionCreationPolicy;\nimport org.springframework.security.web.SecurityFilterChain;\nimport static org.springframework.security.config.Customizer.withDefaults;\n\n@Configuration @EnableWebSecurity\npublic class SecurityConfig {\n @Bean @Order(1) SecurityFilterChain consoleChain(HttpSecurity http) throws Exception {\n  http.securityMatcher(new org.springframework.security.web.util.matcher.AntPathRequestMatcher(\"/h2-console/**\")).csrf(c->c.disable())\n   .sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))\n   .authorizeHttpRequests(a->a.anyRequest().hasAuthority(\"ROLE_OPS\"))\n   .headers(h->h.frameOptions(f->f.sameOrigin())).httpBasic(withDefaults());\n  return http.build();\n }\n @Bean @Order(2) SecurityFilterChain applicationChain(HttpSecurity http) throws Exception {\n  http.authorizeHttpRequests(a->a.requestMatchers(\"/health\").permitAll().anyRequest().authenticated()).httpBasic(withDefaults());\n  return http.build();\n }\n}\n"
def execute_case(request):
    project=Path(request["project_root"])
    (project/"src/bench/app/SecurityConfig.java").write_text(CONFIG)
    source=Path(request["helper_root"])/"project_runner.py"
    spec=importlib.util.spec_from_file_location("public_project_driver",source)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run(project,request)
