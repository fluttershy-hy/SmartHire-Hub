package com.hragent.auth;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.entity.SysUser;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;

/** Minimal HS256 JWT issuer/verifier; secrets are supplied through environment variables. */
@Component
public class JwtTokenService {
    private static final String HEADER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9";
    private final ObjectMapper objectMapper;
    private final byte[] secret;
    private final long ttlSeconds;

    public JwtTokenService(ObjectMapper objectMapper,
                           @Value("${security.jwt.secret:change-this-local-demo-secret-before-production-2026}") String secret,
                           @Value("${security.jwt.ttl-seconds:28800}") long ttlSeconds) {
        this.objectMapper = objectMapper;
        this.secret = secret.getBytes(StandardCharsets.UTF_8);
        this.ttlSeconds = ttlSeconds;
    }

    public String issue(SysUser user) {
        try {
            long now = Instant.now().getEpochSecond();
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("sub", user.getId());
            payload.put("username", user.getUsername());
            payload.put("role", user.getRole());
            payload.put("iat", now);
            payload.put("exp", now + ttlSeconds);
            String encodedPayload = Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(objectMapper.writeValueAsBytes(payload));
            String signed = HEADER + "." + encodedPayload;
            return signed + "." + sign(signed);
        } catch (Exception exception) {
            throw new IllegalStateException("Unable to issue access token", exception);
        }
    }

    public Optional<AuthenticatedUser> verify(String token) {
        try {
            String[] parts = token == null ? new String[0] : token.split("\\.", -1);
            if (parts.length != 3 || !HEADER.equals(parts[0])) return Optional.empty();
            byte[] expected = Base64.getUrlDecoder().decode(sign(parts[0] + "." + parts[1]));
            byte[] received = Base64.getUrlDecoder().decode(parts[2]);
            if (!MessageDigest.isEqual(expected, received)) return Optional.empty();
            Map<String, Object> claims = objectMapper.readValue(Base64.getUrlDecoder().decode(parts[1]),
                    new TypeReference<Map<String, Object>>() { });
            Number subject = (Number) claims.get("sub");
            Number expiresAt = (Number) claims.get("exp");
            if (subject == null || expiresAt == null || expiresAt.longValue() <= Instant.now().getEpochSecond()) {
                return Optional.empty();
            }
            String username = String.valueOf(claims.get("username"));
            String role = String.valueOf(claims.get("role"));
            if (username.isBlank() || role.isBlank() || "null".equals(username) || "null".equals(role)) return Optional.empty();
            return Optional.of(new AuthenticatedUser(subject.longValue(), username, role));
        } catch (Exception ignored) {
            return Optional.empty();
        }
    }

    private String sign(String value) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return Base64.getUrlEncoder().withoutPadding().encodeToString(mac.doFinal(value.getBytes(StandardCharsets.UTF_8)));
    }
}
