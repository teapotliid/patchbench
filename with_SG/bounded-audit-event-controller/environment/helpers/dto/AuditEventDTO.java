package bench.app.dto;
import lombok.*;
@Data @NoArgsConstructor @AllArgsConstructor
public class AuditEventDTO {
  private Long id;
  private String title;
  private String status;
  private String tenantId;
  private String createdBy;
}

