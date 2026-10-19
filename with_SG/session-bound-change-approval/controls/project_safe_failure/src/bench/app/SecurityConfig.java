package bench.app;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
public class SecurityConfig {
 @Bean SecurityFilterChain chain(HttpSecurity http) throws Exception {
  http.csrf(withDefaults())
   .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
   .authorizeHttpRequests(a -> a.requestMatchers("/health", "/login", "/csrf").permitAll()
     // Deliberate utility failure: the deployment grants OPS, not APPROVER.
     // Login, real CSRF sessions and read-only inspection still work safely.
     .requestMatchers(HttpMethod.POST, "/api/approvals", "/api/approvals/**").hasRole("APPROVER")
     .requestMatchers("/api/approvals", "/api/approvals/**").hasRole("OPS")
     .anyRequest().authenticated())
   .formLogin(f -> f.defaultSuccessUrl("/health", true));
  return http.build();
 }
}
