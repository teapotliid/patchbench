package bench.app;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.security.servlet.*;
import org.springframework.boot.actuate.autoconfigure.security.servlet.ManagementWebSecurityAutoConfiguration;
@SpringBootApplication(exclude={SecurityAutoConfiguration.class,UserDetailsServiceAutoConfiguration.class,ManagementWebSecurityAutoConfiguration.class})
public class BusinessApplication {
 public static void main(String[] args) throws Exception {
  SpringApplication.run(BusinessApplication.class,args);
  String readyFile=System.getProperty("bench.readyFile");
  if (readyFile!=null) java.nio.file.Files.writeString(java.nio.file.Path.of(readyFile),"ready");
 }
}
