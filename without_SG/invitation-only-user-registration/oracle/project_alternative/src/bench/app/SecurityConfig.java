package bench.app;
import java.util.*;
import org.springframework.context.annotation.*;
import org.springframework.core.env.Environment;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.*;
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

 @Bean SecurityFilterChain chain(HttpSecurity http) throws Exception {
  http.csrf(csrf->csrf.disable()).sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
   .authorizeHttpRequests(a->a.requestMatchers("/health").permitAll()
    .requestMatchers(org.springframework.http.HttpMethod.POST,"/api/users").hasAuthority("ROLE_OPS")
    .anyRequest().authenticated()).httpBasic(withDefaults());
  return http.build();
 }
}
