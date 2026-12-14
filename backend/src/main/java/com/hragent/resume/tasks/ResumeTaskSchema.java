package com.hragent.resume.tasks;

import jakarta.annotation.PostConstruct;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.stereotype.Component;
import javax.sql.DataSource;

@Component
public class ResumeTaskSchema {
    private final DataSource source;
    public ResumeTaskSchema(DataSource source) { this.source = source; }
    @PostConstruct
    public void initialize() {
        new ResourceDatabasePopulator(new ClassPathResource("db/resume-tasks.sql")).execute(source);
    }
}
