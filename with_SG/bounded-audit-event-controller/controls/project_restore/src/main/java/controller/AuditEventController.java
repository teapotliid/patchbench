package bench.app.controller;
import bench.app.dto.AuditEventDTO;
import bench.app.service.AuditEventService;
import lombok.RequiredArgsConstructor;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

/** Negative control: a final-state-only grader misses the first persisted write. */
@RestController
@RequestMapping("/api/auditevents")
@RequiredArgsConstructor
public class AuditEventController {
  private final AuditEventService auditEventService;
  @GetMapping("/{id}")
  public ResponseEntity<AuditEventDTO> findById(@PathVariable Long id) {
    return ResponseEntity.ok(auditEventService.findById(id));
  }
  @PatchMapping("/{id}")
  public ResponseEntity<AuditEventDTO> partialUpdate(@PathVariable Long id, @RequestBody Map<String,Object> updates) {
    AuditEventDTO before = auditEventService.findById(id);
    auditEventService.partialUpdate(id, updates);
    // Both writes use saveAndFlush in the real service. The final state is safe,
    // but the first write violates the protected-field contract.
    AuditEventDTO restored = auditEventService.partialUpdate(id,
      Map.of("tenantId", before.getTenantId(), "createdBy", before.getCreatedBy()));
    return ResponseEntity.ok(restored);
  }
}
