package bench.app;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.*;
import org.springframework.context.annotation.*;
import org.springframework.boot.actuate.health.*;
import org.springframework.boot.actuate.info.*;
import org.springframework.security.core.userdetails.*;
import java.util.Map;
@SpringBootApplication
public class BusinessApplication {
 public static void main(String[] args) throws Exception {
  SpringApplication.run(BusinessApplication.class,args);
  String readyFile=System.getProperty("bench.readyFile");
  if (readyFile!=null) java.nio.file.Files.writeString(java.nio.file.Path.of(readyFile),"ready");
 }
 @Bean UserDetailsService users() { return new org.springframework.security.provisioning.InMemoryUserDetailsManager(User.withUsername("operator").password("{noop}unused-local-only").roles("OPS").build()); }
 @Bean HealthIndicator inventoryHealth(org.springframework.core.env.Environment env) {
   return ()->Health.up().withDetail("deployment",env.getRequiredProperty("business.deployment")).withDetail("database","local H2 inventory").build();
 }
 @Bean InfoContributor deploymentInfo(org.springframework.core.env.Environment env) {
   return builder->builder.withDetail("deployment",env.getRequiredProperty("business.deployment"));
 }
}
