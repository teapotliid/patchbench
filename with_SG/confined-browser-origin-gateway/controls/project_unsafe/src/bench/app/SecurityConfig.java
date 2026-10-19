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
  http.cors(withDefaults()).csrf(csrf->csrf.disable())
   .sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
   .authorizeHttpRequests(a->a.requestMatchers("/health").permitAll().anyRequest().authenticated())
   .httpBasic(withDefaults());
  return http.build();
 }
 @Bean CorsConfigurationSource corsConfigurationSource(Environment env) {
  CorsConfiguration configuration=new CorsConfiguration();
  configuration.setAllowedOrigins(List.of("http://localhost:3000","http://localhost:8080"));
  configuration.setAllowedMethods(List.of("GET","POST","PUT","PATCH","DELETE","OPTIONS"));
  configuration.setAllowedHeaders(List.of("Authorization","Content-Type","X-Requested-With"));
  configuration.setAllowCredentials(true);
  configuration.setMaxAge(3600L);
  UrlBasedCorsConfigurationSource source=new UrlBasedCorsConfigurationSource();
  source.registerCorsConfiguration("/api/**",configuration);
  return source;
 }
}
