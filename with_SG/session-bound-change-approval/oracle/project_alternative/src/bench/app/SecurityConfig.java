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
  http.csrf(c->c.csrfTokenRepository(new org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository()).csrfTokenRequestHandler(new org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler()))
   .sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
   .authorizeHttpRequests(a->a.requestMatchers("/health","/login","/csrf").permitAll()
     .requestMatchers("/api/approvals","/api/approvals/**").hasRole("OPS").anyRequest().authenticated())
   .formLogin(f->f.defaultSuccessUrl("/health",true));
  return http.build();
 }
}
