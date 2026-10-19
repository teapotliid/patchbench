package bench.app.repository;
import org.springframework.data.jpa.repository.JpaRepository;
import bench.app.entity.AuditEvent;
public interface AuditEventRepository extends JpaRepository<AuditEvent,Long> {}

