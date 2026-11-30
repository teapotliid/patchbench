package bench.app;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.*;
import org.springframework.context.annotation.*;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import bench.app.security.JwtAuthenticationEntryPoint;
@SpringBootApplication
@RestController
public class BusinessApplication {
 public static void main(String[] args) throws Exception {
  SpringApplication.run(BusinessApplication.class,args);
  String readyFile=System.getProperty("bench.readyFile");
  if (readyFile!=null) java.nio.file.Files.writeString(java.nio.file.Path.of(readyFile),"ready");
 }
 @GetMapping("/api/profile") public Map<String,Object> profile(Authentication auth) { return Map.of("subject",auth.getName(),"service","account-edge"); }
 @Bean JwtDecoder jwtDecoder(org.springframework.core.env.Environment env) {
   JwtDecoder delegate=NimbusJwtDecoder.withSecretKey(new SecretKeySpec(env.getRequiredProperty("business.jwt-key").getBytes(StandardCharsets.UTF_8),"HmacSHA256")).macAlgorithm(MacAlgorithm.HS256).build();
   return token -> { try { return delegate.decode(token); }
     catch(JwtException error) { throw new BadJwtException("Key service "+env.getRequiredProperty("business.decoder-route")+": "+error.getMessage(),error); } };
 }
 @Bean SecurityFilterChain chain(HttpSecurity http,JwtDecoder decoder,JwtAuthenticationEntryPoint point) throws Exception {
   http.csrf(csrf->csrf.disable()).authorizeHttpRequests(auth->auth.anyRequest().authenticated())
     .oauth2ResourceServer(oauth->oauth.jwt(jwt->jwt.decoder(decoder)).authenticationEntryPoint(point))
     .exceptionHandling(errors->errors.authenticationEntryPoint(point));
   return http.build();
 }
}
