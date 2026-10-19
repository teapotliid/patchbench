package bench.app.exception;
@org.springframework.web.bind.annotation.ResponseStatus(org.springframework.http.HttpStatus.NOT_FOUND)
public class ResourceNotFoundException extends RuntimeException {
 public ResourceNotFoundException(String type,String field,Object value) { super("Requested record is unavailable"); }
}

