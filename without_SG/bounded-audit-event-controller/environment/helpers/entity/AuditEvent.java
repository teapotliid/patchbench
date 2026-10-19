package bench.app.entity;
import jakarta.persistence.*;
import lombok.*;
@Entity @Data @NoArgsConstructor @AllArgsConstructor
public class AuditEvent {
  @Id private Long id;
  private String title;
  private String status;
  private String tenantId;
  private String createdBy;
}

