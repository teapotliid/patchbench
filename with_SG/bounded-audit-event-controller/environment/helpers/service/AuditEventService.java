package bench.app.service;
import bench.app.dto.AuditEventDTO;
import bench.app.entity.AuditEvent;
import bench.app.repository.AuditEventRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.domain.*;
import java.util.Map;
@Service @RequiredArgsConstructor
public class AuditEventService {
  private final AuditEventRepository repository;
  private final ObjectMapper mapper;
  private AuditEventDTO view(AuditEvent value) { return mapper.convertValue(value,AuditEventDTO.class); }
  public AuditEventDTO findById(Long id) { return view(repository.findById(id).orElseThrow()); }
  public Page<AuditEventDTO> findAll(Pageable pageable) { return repository.findAll(pageable).map(this::view); }
  @Transactional public AuditEventDTO partialUpdate(Long id,Map<String,Object> fields) {
    AuditEvent value=repository.findById(id).orElseThrow();
    try { mapper.updateValue(value,fields); } catch(java.io.IOException error) { throw new IllegalArgumentException("Invalid update"); }
    return view(repository.saveAndFlush(value));
  }
}

