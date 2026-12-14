
package com.hragent.tools;

import jakarta.annotation.PostConstruct;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.stereotype.Component;
import javax.sql.DataSource;

@Component
public class ExecutionSchema {
    private final DataSource dataSource;
    public ExecutionSchema(DataSource dataSource) { this.dataSource = dataSource; }
    @PostConstruct
    public void initialize() {
        new ResourceDatabasePopulator(new ClassPathResource("db/agent-execution.sql")).execute(dataSource);
        ensureColumn("result_hash", "VARCHAR(64)");
        ensureColumn("routing_duration_ms", "BIGINT NOT NULL DEFAULT 0");
    }

    private void ensureColumn(String name, String definition) {
        org.springframework.jdbc.core.JdbcTemplate jdbc = new org.springframework.jdbc.core.JdbcTemplate(dataSource);
        String query = "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='agent_tool_audit' AND column_name=?";
        Integer count = jdbc.queryForObject(query, Integer.class, name);
        if (count != null && count == 0) {
            try { jdbc.execute("ALTER TABLE agent_tool_audit ADD COLUMN " + name + " " + definition); }
            catch (org.springframework.dao.DataAccessException error) {
                Integer existing = jdbc.queryForObject(query, Integer.class, name);
                if (existing == null || existing == 0) throw error;
            }
        }
    }
}
