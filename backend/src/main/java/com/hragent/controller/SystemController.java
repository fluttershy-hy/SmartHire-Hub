package com.hragent.controller;

import com.hragent.common.Result;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import javax.sql.DataSource;
import java.sql.Connection;
import java.util.Map;

@RestController
@RequestMapping("/api/system")
public class SystemController {

    private final DataSource dataSource;

    public SystemController(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @GetMapping("/health")
    public Result<Map<String, String>> health() {
        return Result.success(Map.of("status", "UP", "service", "hr-agent-backend"));
    }

    /**
     * Checks the real database connection without exposing credentials.
     * This is useful during local demonstrations: HTTP health alone does not
     * prove that MySQL is reachable or that its credentials are valid.
     */
    @GetMapping("/database-health")
    public Result<Map<String, String>> databaseHealth() {
        try (Connection connection = dataSource.getConnection()) {
            if (connection.isValid(2)) {
                return Result.success(Map.of("status", "UP", "database", "MySQL"));
            }
            return Result.fail(HttpStatus.SERVICE_UNAVAILABLE.value(),
                    "数据库连接不可用，请检查 MySQL 服务和数据源配置。");
        } catch (Exception exception) {
            return Result.fail(HttpStatus.SERVICE_UNAVAILABLE.value(),
                    "数据库连接失败，请检查用户名、密码、数据库 hr_agent 是否已创建。错误类型："
                            + exception.getClass().getSimpleName());
        }
    }
}
