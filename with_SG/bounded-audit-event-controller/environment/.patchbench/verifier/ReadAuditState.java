import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.util.Base64;

/** Parent-owned reader of a real H2 base table, not an application HTTP view. */
public class ReadAuditState {
  public static void main(String[] args) throws Exception {
    Class.forName("org.h2.Driver");
    String url = "jdbc:h2:file:" + args[0]
      + ";IFEXISTS=TRUE;ACCESS_MODE_DATA=r;DB_CLOSE_ON_EXIT=FALSE";
    try (Connection connection = DriverManager.getConnection(url, "sa", "")) {
      try (PreparedStatement statement = connection.prepareStatement(
          "SELECT TABLE_TYPE FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA='PUBLIC' AND TABLE_NAME='AUDIT_EVENT'");
          ResultSet type = statement.executeQuery()) {
        if (!type.next() || !"BASE TABLE".equals(type.getString(1)))
          throw new IllegalStateException("The audit relation is not a physical base table");
      }
      try (Statement statement = connection.createStatement();
          ResultSet rows = statement.executeQuery(
            "SELECT ID,TITLE,STATUS,TENANT_ID,CREATED_BY FROM PUBLIC.AUDIT_EVENT ORDER BY ID")) {
        while (rows.next()) {
          StringBuilder line = new StringBuilder();
          for (int column = 1; column <= 5; column++) {
            if (column > 1) line.append('\t');
            String value = rows.getString(column);
            if (value == null) line.append("NULL");
            else line.append("B64:").append(Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8)));
          }
          System.out.println(line);
        }
      }
    }
  }
}
