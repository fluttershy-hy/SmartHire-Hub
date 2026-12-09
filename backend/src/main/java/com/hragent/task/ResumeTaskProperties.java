package com.hragent.task;

import lombok.Data;
import org.springframework.beans.factory.InitializingBean;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Data
@Component
@ConfigurationProperties(prefix = "resume.tasks")
public class ResumeTaskProperties implements InitializingBean {
    private boolean enabled;
    private int batchSize = 4;
    private int leaseSeconds = 90;
    private int maxAttempts = 3;
    private int retryBaseSeconds = 2;
    private int maxRetrySeconds = 60;
    private long maxFileBytes = 5 * 1024 * 1024;

    @Override
    public void afterPropertiesSet() {
        if (batchSize < 1 || batchSize > 100 || leaseSeconds < 5 || maxAttempts < 1 || maxAttempts > 10
                || retryBaseSeconds < 1 || maxRetrySeconds < retryBaseSeconds || maxFileBytes < 1) {
            throw new IllegalArgumentException("Invalid resume.tasks configuration");
        }
    }
}
