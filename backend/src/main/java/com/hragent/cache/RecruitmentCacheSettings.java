package com.hragent.cache;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Data
@Component
@ConfigurationProperties("recruitment.cache")
public class RecruitmentCacheSettings {
    private boolean enabled = false;
    private String namespace = "smarthire:recruitment:v1";
    private int ttlSeconds = 15;
    private int jitterSeconds = 3;
    private int lockMillis = 5000;
    private int waitMillis = 750;
    private int redisTimeoutMillis = 250;
    private int redisCooldownMillis = 2000;
    private int fallbackTtlMillis = 500;
    private int maxDbLoads = 4;

    public void validate() {
        if (namespace == null || !namespace.matches("[a-zA-Z0-9:_-]{1,100}")
                || ttlSeconds < 1 || ttlSeconds > 3600 || jitterSeconds < 0 || jitterSeconds > 60
                || lockMillis < 100 || waitMillis < 10 || waitMillis > 10000
                || redisTimeoutMillis < 10 || redisTimeoutMillis > 2000
                || redisCooldownMillis < 100 || fallbackTtlMillis < 0 || fallbackTtlMillis > 2000
                || maxDbLoads < 1 || maxDbLoads > 32)
            throw new IllegalArgumentException("Invalid recruitment cache settings");
    }
}
