package bench.app.controller;
import java.util.*;
public record AuditPatch(String title,String status) {
 public Map<String,Object> asMap() {
  Map<String,Object> value=new HashMap<>();
  if(title!=null) value.put("title",title);
  if(status!=null) value.put("status",status);
  return value;
 }
}
