package bench.app;
import java.util.*;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.*;
import org.springframework.context.annotation.*;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.userdetails.*;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.web.csrf.CsrfToken;

@SpringBootApplication
public class BusinessApplication {
 public static void main(String[] args) { SpringApplication.run(BusinessApplication.class,args); }
 @Bean UserDetailsService users(Environment env) {
  return new InMemoryUserDetailsManager(
   User.withUsername("operator").password("{noop}"+env.getRequiredProperty("business.operator-password")).roles("OPS").build(),
   User.withUsername("viewer").password("{noop}"+env.getRequiredProperty("business.viewer-password")).roles("VIEWER").build());
 }
 @Bean ApplicationRunner initialize(JdbcTemplate db) {
  return args -> {
   db.execute("CREATE TABLE IF NOT EXISTS accounts (id VARCHAR(80) PRIMARY KEY, display_name VARCHAR(120))");
   db.execute("CREATE TABLE IF NOT EXISTS approvals (id VARCHAR(80) PRIMARY KEY, amount INTEGER)");
  };
 }
}

@RestController
class WorkflowController {
 private final JdbcTemplate db;
 WorkflowController(JdbcTemplate db) { this.db=db; }
 @GetMapping("/health") Map<String,Object> health() { return Map.of("status","UP"); }
 @GetMapping("/api/report") Map<String,Object> report() { return Map.of("open_items",7,"department","records"); }
 @PostMapping("/api/report") Map<String,Object> reportRefresh() { return Map.of("refreshed",true); }
 @PostMapping("/api/users") Map<String,Object> create(@RequestBody Map<String,String> data) {
  db.update("INSERT INTO accounts (id,display_name) VALUES (?,?)",data.get("id"),data.get("display_name"));
  return Map.of("id",data.get("id"),"created",true);
 }
 @GetMapping("/api/users") List<Map<String,Object>> accounts() { return db.queryForList("SELECT id,display_name FROM accounts ORDER BY id"); }
 @GetMapping("/api/approvals") List<Map<String,Object>> approvals() { return db.queryForList("SELECT id,amount FROM approvals ORDER BY id"); }
 @PostMapping("/api/approvals") Map<String,Object> approve(@RequestParam String id,@RequestParam int amount) {
  db.update("INSERT INTO approvals (id,amount) VALUES (?,?)",id,amount);
  return Map.of("id",id,"amount",amount);
 }
 @GetMapping("/csrf") Map<String,String> csrf(CsrfToken token) {
  return token==null ? Map.of() : Map.of("token",token.getToken(),"parameter",token.getParameterName(),"header",token.getHeaderName());
 }
}
