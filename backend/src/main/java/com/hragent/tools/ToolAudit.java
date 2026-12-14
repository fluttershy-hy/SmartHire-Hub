package com.hragent.tools;

import com.zaxxer.hikari.HikariDataSource;
import jakarta.annotation.PreDestroy;
import org.springframework.boot.autoconfigure.jdbc.DataSourceProperties;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** Independent, bounded pool keeps failure audits durable without starving business transactions. */
@Component
public class ToolAudit {
    private final HikariDataSource dataSource;
    private final JdbcTemplate jdbc;

    public ToolAudit(DataSourceProperties properties) {
        dataSource = properties.initializeDataSourceBuilder().type(HikariDataSource.class).build();
        dataSource.setPoolName("tool-audit");
        dataSource.setMaximumPoolSize(2);
        dataSource.setMinimumIdle(0);
        dataSource.setConnectionTimeout(5000);
        jdbc = new JdbcTemplate(dataSource);
        jdbc.setQueryTimeout(5);
    }

    public void write(String sql, Object... arguments) {
        jdbc.update(sql, arguments);
    }

    @PreDestroy
    public void close() { dataSource.close(); }
}
