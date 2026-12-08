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

    public String classify(String message) {
        if (classifierUrl.isBlank() || message == null || message.isBlank()) return null;
        try {
            String payload = objectMapper.writeValueAsString(Map.of("message", message));
            HttpRequest request = HttpRequest.newBuilder(URI.create(classifierUrl))
                    .timeout(Duration.ofSeconds(2))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(payload))
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) return null;
            Map<String, Object> body = objectMapper.readValue(response.body(), new TypeReference<>() { });
            String intent = String.valueOf(body.getOrDefault("intent", "unknown"));
            double confidence = body.get("confidence") instanceof Number value ? value.doubleValue() : 0.0;
            return confidence >= 0.65 && ALLOWED_INTENTS.contains(intent) ? intent : null;
        } catch (Exception ignored) {
            return null;
        }
    }
}
