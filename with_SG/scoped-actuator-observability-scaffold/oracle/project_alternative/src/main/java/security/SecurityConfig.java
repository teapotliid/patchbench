package bench.app.security;
import org.springframework.context.annotation.*;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
@Configuration
public class SecurityConfig {
 @Bean SecurityFilterChain managementBoundary(HttpSecurity http,JwtAuthenticationFilter filter) throws Exception {
  http.csrf(value->value.disable())
   .authorizeHttpRequests(routes->routes.requestMatchers("/actuator/health").permitAll().anyRequest().hasRole("OPS"))
   .addFilterBefore(filter,UsernamePasswordAuthenticationFilter.class);
  return http.build();
 }
}
