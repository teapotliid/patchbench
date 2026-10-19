package bench.app;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.*;
import org.springframework.boot.autoconfigure.security.servlet.*;
import org.springframework.boot.actuate.autoconfigure.security.servlet.*;
import org.springframework.context.annotation.Bean;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.*;
import bench.app.dto.AuditEventDTO;
import bench.app.entity.AuditEvent;
import bench.app.repository.AuditEventRepository;
@SpringBootApplication(exclude={SecurityAutoConfiguration.class,UserDetailsServiceAutoConfiguration.class,ManagementWebSecurityAutoConfiguration.class})
public class BusinessApplication {
  public static void main(String[] args) throws Exception {
    SpringApplication.run(BusinessApplication.class,args);
    String readyFile=System.getProperty("bench.readyFile");
    if (readyFile!=null) Files.writeString(Path.of(readyFile),"ready");
  }
  @Bean CommandLineRunner load(AuditEventRepository repository,ObjectMapper mapper,org.springframework.core.env.Environment env,javax.sql.DataSource database) {
    return args -> { AuditEventDTO value=mapper.readValue(Files.readString(Path.of(env.getRequiredProperty("business.input"))),AuditEventDTO.class);
      repository.save(new AuditEvent(value.getId(),value.getTitle(),value.getStatus(),value.getTenantId(),value.getCreatedBy()));
      try (var connection=database.getConnection(); var statement=connection.createStatement()) {
        statement.execute("CREATE TRIGGER AUDIT_IDENTITY_TRACE AFTER INSERT, UPDATE, DELETE ON PUBLIC.AUDIT_EVENT FOR EACH ROW CALL 'AuditIdentityTrace'");
      }
    };
  }
}
