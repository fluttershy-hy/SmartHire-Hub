package com.hragent.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Map;
import java.util.Set;

/** Optional LLM-backed intent selector. It can only select an allowlisted backend route. */
@Service
public class RecruitmentIntentClassifier {
    private static final Set<String> ALLOWED_INTENTS = Set.of(
            "leave_apply", "recruitment_report", "interview_schedule", "candidate_ranking", "jd_lookup"
    );

    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;
    private final String classifierUrl;

    public RecruitmentIntentClassifier(
            ObjectMapper objectMapper,
            @Value("${recruitment-agent.intent-classifier-url:}") String classifierUrl
    ) {
        this.objectMapper = objectMapper;
        this.httpClient = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(1)).build();
        this.classifierUrl = classifierUrl == null ? "" : classifierUrl.trim();
    }

    private final ThreadLocal<Long> classificationStarted = new ThreadLocal<>();
    private final ThreadLocal<Map<String,String>> diagnostics = new ThreadLocal<>();
    public Map<String,String> diagnostics() {
        Map<String,String> result = diagnostics.get();
        diagnostics.remove();
        java.util.Map<String,String> observed = new java.util.HashMap<>(result == null
                ? Map.of("modelVersion", "rules", "promptVersion", "not_applicable", "fallbackReason", "") : result);
        Long started = classificationStarted.get();
        observed.put("routingDurationMs", Long.toString(started == null ? 0 : (System.nanoTime() - started) / 1_000_000));
        classificationStarted.remove();
        return observed;
    }
    private void decision(String mode, String reason) {
        diagnostics.set(Map.of("modelVersion", mode, "promptVersion", "not_applicable", "fallbackReason", reason));
    }
    public String classify(String message) {
        classificationStarted.set(System.nanoTime());
        decision("rules", "classifier_not_configured");
        if (classifierUrl.isBlank() || message == null || message.isBlank()) return null;
        try {
            String payload = objectMapper.writeValueAsString(Map.of("message", message));
            HttpRequest request = HttpRequest.newBuilder(URI.create(classifierUrl))
                    .timeout(Duration.ofSeconds(2))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(payload))
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) { decision("rules", "classifier_http_error"); return null; }
            Map<String, Object> body = objectMapper.readValue(response.body(), new TypeReference<>() { });
            String intent = String.valueOf(body.getOrDefault("intent", "unknown"));
            double confidence = body.get("confidence") instanceof Number value ? value.doubleValue() : 0.0;
            if (confidence >= 0.65 && ALLOWED_INTENTS.contains(intent)) {
                String source = String.valueOf(body.getOrDefault("source", "unreported"));
                decision(String.valueOf(body.getOrDefault("model", "remote-" + source)),
                        source.startsWith("rule") ? "remote_rules" : "");
                Map<String,String> metadata = new java.util.HashMap<>(diagnostics.get());
                metadata.put("promptVersion", String.valueOf(body.getOrDefault("promptVersion", "unreported")));
                if (body.get("usage") instanceof Map<?,?> usage
                        && usage.get("total_tokens") instanceof Number count && count.longValue() >= 0)
                    metadata.put("tokenUsage", Long.toString(count.longValue()));
                diagnostics.set(metadata);
                return intent;
            }
            decision("rules", "invalid_or_low_confidence_intent");
            return null;
        } catch (Exception ignored) {
            decision("rules", ignored instanceof java.net.http.HttpTimeoutException ? "classifier_timeout" : "classifier_unavailable_or_invalid");
            return null;
        }
    }
}
