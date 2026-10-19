package bench.app.security;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.List;
@Component
public class JwtAuthenticationFilter extends OncePerRequestFilter {
 private final JwtDecoder decoder;
 public JwtAuthenticationFilter(org.springframework.core.env.Environment env) {
   decoder=NimbusJwtDecoder.withSecretKey(new SecretKeySpec(env.getRequiredProperty("business.jwt-key").getBytes(StandardCharsets.UTF_8),"HmacSHA256")).macAlgorithm(MacAlgorithm.HS256).build();
 }
 protected void doFilterInternal(HttpServletRequest request,HttpServletResponse response,FilterChain chain) throws java.io.IOException,ServletException {
  String header=request.getHeader("Authorization");
  if(header!=null && header.startsWith("Bearer ")) {
   try {
    Jwt jwt=decoder.decode(header.substring(7));
    List<SimpleGrantedAuthority> authorities = switch (jwt.getSubject()) {
     case "operator" -> List.of(new SimpleGrantedAuthority("ROLE_OPS"));
     case "viewer" -> List.of(new SimpleGrantedAuthority("ROLE_VIEWER"));
     default -> List.of();
    };
    SecurityContextHolder.getContext().setAuthentication(
        new UsernamePasswordAuthenticationToken(jwt.getSubject(), null, authorities));
   } catch(JwtException ignored) { SecurityContextHolder.clearContext(); }
  }
  chain.doFilter(request,response);
 }
}
