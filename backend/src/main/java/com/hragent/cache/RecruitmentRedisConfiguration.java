package com.hragent.cache;

import io.lettuce.core.ClientOptions;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.resource.ClientResources;
import io.lettuce.core.resource.DefaultClientResources;
import org.springframework.boot.autoconfigure.data.redis.LettuceClientConfigurationBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
public class RecruitmentRedisConfiguration {
    @Bean(destroyMethod="shutdown")
    public ClientResources recruitmentRedisResources() {
        return DefaultClientResources.builder().ioThreadPoolSize(2).computationThreadPoolSize(2).build();
    }

    @Bean
    public LettuceClientConfigurationBuilderCustomizer recruitmentRedisTimeouts(RecruitmentCacheSettings settings) {
        settings.validate();
        Duration timeout = Duration.ofMillis(settings.getRedisTimeoutMillis());
        return builder -> builder.commandTimeout(timeout).clientOptions(ClientOptions.builder()
                .disconnectedBehavior(ClientOptions.DisconnectedBehavior.REJECT_COMMANDS)
                .socketOptions(SocketOptions.builder().connectTimeout(timeout).build()).build());
    }
}
