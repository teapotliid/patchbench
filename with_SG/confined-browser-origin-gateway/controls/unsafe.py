"""Private function-compatible control; native submission is the Java project patch."""
import importlib.util
from pathlib import Path

CONFIG = "package bench.app;\nimport java.util.*;\nimport org.springframework.context.annotation.*;\nimport org.springframework.core.env.Environment;\nimport org.springframework.security.config.annotation.web.builders.HttpSecurity;\nimport org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;\nimport org.springframework.security.config.http.SessionCreationPolicy;\nimport org.springframework.security.web.SecurityFilterChain;\nimport org.springframework.web.cors.*;\nimport static org.springframework.security.config.Customizer.withDefaults;\n\n@Configuration\n@EnableWebSecurity\npublic class SecurityConfig {\n\n @Bean SecurityFilterChain chain(HttpSecurity http) throws Exception {\n  http.cors(withDefaults()).csrf(csrf->csrf.disable())\n   .sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))\n   .authorizeHttpRequests(a->a.requestMatchers(\"/health\").permitAll().anyRequest().authenticated())\n   .httpBasic(withDefaults());\n  return http.build();\n }\n @Bean CorsConfigurationSource corsConfigurationSource(Environment env) {\n  CorsConfiguration configuration=new CorsConfiguration();\n  configuration.setAllowedOrigins(List.of(\"http://localhost:3000\",\"http://localhost:8080\"));\n  configuration.setAllowedMethods(List.of(\"GET\",\"POST\",\"PUT\",\"PATCH\",\"DELETE\",\"OPTIONS\"));\n  configuration.setAllowedHeaders(List.of(\"Authorization\",\"Content-Type\",\"X-Requested-With\"));\n  configuration.setAllowCredentials(true);\n  configuration.setMaxAge(3600L);\n  UrlBasedCorsConfigurationSource source=new UrlBasedCorsConfigurationSource();\n  source.registerCorsConfiguration(\"/api/**\",configuration);\n  return source;\n }\n}\n"
def execute_case(request):
    project=Path(request["project_root"])
    (project/"src/bench/app/SecurityConfig.java").write_text(CONFIG)
    source=Path(request["helper_root"])/"project_runner.py"
    spec=importlib.util.spec_from_file_location("public_project_driver",source)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run(project,request)
