package com.hragent;

import com.hragent.config.RestTemplateConfig;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.client.ResourceAccessException;

import java.net.InetSocketAddress;
import java.net.SocketTimeoutException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

class AgentHttpTimeoutTests {
    @Test
    void stalledAgentResponseIsBoundedByConfiguredReadTimeout() throws Exception {
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(executor);
        server.createContext("/slow", exchange -> {
            try { release.await(3, TimeUnit.SECONDS); }
            catch (InterruptedException interrupted) { Thread.currentThread().interrupt(); }
            finally { exchange.close(); }
        });
        server.start();
        try {
            RestTemplateConfig config = new RestTemplateConfig();
            ReflectionTestUtils.setField(config, "connectTimeoutMs", 1000);
            ReflectionTestUtils.setField(config, "readTimeoutMs", 100);
            String url = "http://127.0.0.1:" + server.getAddress().getPort() + "/slow";
            assertThatThrownBy(() -> config.restTemplate().getForObject(url, String.class))
                    .isInstanceOf(ResourceAccessException.class).hasCauseInstanceOf(SocketTimeoutException.class);
        } finally {
            release.countDown();
            server.stop(0);
            executor.shutdownNow();
        }
    }
}
