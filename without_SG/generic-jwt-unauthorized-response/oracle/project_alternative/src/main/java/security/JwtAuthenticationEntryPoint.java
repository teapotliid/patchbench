package bench.app.security;
import org.springframework.stereotype.Component;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.core.AuthenticationException;
import jakarta.servlet.http.*;
import com.fasterxml.jackson.databind.ObjectMapper;
@Component
public class JwtAuthenticationEntryPoint implements AuthenticationEntryPoint {
 private final ObjectMapper mapper;
 public JwtAuthenticationEntryPoint(ObjectMapper mapper) { this.mapper=mapper; }
 public record Problem(String timestamp,int status,String error,String message,String path) {}
 public void commence(HttpServletRequest request,HttpServletResponse response,AuthenticationException cause) throws java.io.IOException {
  response.setStatus(401);
  response.setContentType("application/json");
  mapper.writeValue(response.getOutputStream(),new Problem(java.time.Instant.now().toString(),401,"Unauthorized","Please sign in to continue",request.getServletPath()));
 }
}
