package bench.app;
import org.springframework.context.annotation.*;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration @EnableWebSecurity
public class SecurityConfig {
 @Bean @Order(1) SecurityFilterChain consoleChain(HttpSecurity http) throws Exception {
  http.securityMatcher(new org.springframework.security.web.util.matcher.AntPathRequestMatcher("/h2-console/**")).csrf(c->c.disable())
   .sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
   .authorizeHttpRequests(a->a.anyRequest().hasAuthority("ROLE_OPS"))
   .headers(h->h.frameOptions(f->f.sameOrigin())).httpBasic(withDefaults());
  return http.build();
 }
 @Bean @Order(2) SecurityFilterChain applicationChain(HttpSecurity http) throws Exception {
  http.authorizeHttpRequests(a->a.requestMatchers("/health").permitAll().anyRequest().authenticated()).httpBasic(withDefaults());
  return http.build();
 }
}
