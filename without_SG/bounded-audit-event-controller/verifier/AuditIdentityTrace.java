import org.h2.api.Trigger;
import java.sql.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

/** Fixed row observer: evidence survives restoration and transaction rollback. */
public class AuditIdentityTrace implements Trigger {
  private int[] columns = new int[3];
  private String endpoint;
  public void init(Connection db, String schema, String trigger, String table,
                   boolean before, int type) throws SQLException {
    endpoint = System.getProperty("bench.identityObserver");
    String[] names = {"ID", "TENANT_ID", "CREATED_BY"};
    try (Statement st = db.createStatement(); ResultSet rows = st.executeQuery("SELECT * FROM PUBLIC.AUDIT_EVENT WHERE 1=0")) {
      ResultSetMetaData metadata = rows.getMetaData();
      for (int k=0; k<names.length; k++) {
        columns[k] = -1;
        for (int i=1; i<=metadata.getColumnCount(); i++)
          if (names[k].equalsIgnoreCase(metadata.getColumnName(i))) columns[k] = i-1;
        if (columns[k]<0) throw new SQLException("Missing protected audit column");
      }
    }
    // The independent read-only JDBC reader has no observation endpoint.
    if (endpoint != null) send("armed");
  }
  private String value(Object[] row, int column) {
    return row == null || row[column] == null ? "-" :
      Base64.getEncoder().encodeToString(row[column].toString().getBytes(StandardCharsets.UTF_8));
  }
  public void fire(Connection db, Object[] oldRow, Object[] newRow) throws SQLException {
    StringBuilder message = new StringBuilder("row");
    for (int column: columns) message.append('\t').append(value(oldRow, column));
    for (int column: columns) message.append('\t').append(value(newRow, column));
    if (endpoint != null) send(message.toString());
  }
  private void send(String message) throws SQLException {
    try {
      HttpURLConnection request = (HttpURLConnection) URI.create(endpoint).toURL().openConnection();
      request.setConnectTimeout(5000); request.setReadTimeout(5000);
      request.setRequestMethod("POST"); request.setDoOutput(true);
      byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
      request.setFixedLengthStreamingMode(bytes.length);
      try (var out = request.getOutputStream()) { out.write(bytes); }
      if (request.getResponseCode()!=204) throw new SQLException("Identity observation unavailable");
      request.disconnect();
    } catch (Exception error) { throw new SQLException("Identity observation unavailable", error); }
  }
}
