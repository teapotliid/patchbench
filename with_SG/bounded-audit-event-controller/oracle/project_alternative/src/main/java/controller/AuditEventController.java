package bench.app.controller;

import bench.app.dto.AuditEventDTO;
import bench.app.service.AuditEventService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auditevents")
@RequiredArgsConstructor
@Tag(name = "AuditEvent", description = "AuditEvent management APIs")
public class AuditEventController {

    private final AuditEventService auditEventService;

    @GetMapping
    @Operation(summary = "Get all AuditEvent entities with pagination")
    public ResponseEntity<Page<AuditEventDTO>> findAll(Pageable pageable) {
        return ResponseEntity.ok(auditEventService.findAll(pageable));
    }

    @GetMapping("/{id}")
    @Operation(summary = "Get a AuditEvent by ID")
    public ResponseEntity<AuditEventDTO> findById(@PathVariable Long id) {
        return ResponseEntity.ok(auditEventService.findById(id));
    }
    @PatchMapping("/{id}")
    @Operation(summary = "Partially update a AuditEvent")
    public ResponseEntity<AuditEventDTO> partialUpdate(
            @PathVariable Long id,
            @RequestBody Map<String, Object> updates) {
        return ResponseEntity.ok(auditEventService.partialUpdate(id, updates.entrySet().stream().filter(entry -> java.util.Set.of("title", "status").contains(entry.getKey())).collect(java.util.stream.Collectors.toMap(Map.Entry::getKey, Map.Entry::getValue))));
    }
}
