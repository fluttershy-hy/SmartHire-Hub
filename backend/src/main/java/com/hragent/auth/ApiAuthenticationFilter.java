package com.hragent.auth;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

/** Enforces Bearer tokens and protects HR-only business operations. */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class ApiAuthenticationFilter extends OncePerRequestFilter {
    public static final String REQUEST_USER_ATTRIBUTE = "authenticatedUser";
    private final JwtTokenService jwtTokenService;
    private final ObjectMapper objectMapper;

    public ApiAuthenticationFilter(JwtTokenService jwtTokenService, ObjectMapper objectMapper) {
        this.jwtTokenService = jwtTokenService;
        this.objectMapper = objectMapper;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI().substring(request.getContextPath().length());
        return !path.startsWith("/api/") || path.equals("/api/user/login") || path.equals("/api/user/register")
                || path.equals("/api/system/health") || "OPTIONS".equalsIgnoreCase(request.getMethod());
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String header = request.getHeader("Authorization");
        if (header == null || !header.startsWith("Bearer ")) {
            writeError(response, HttpServletResponse.SC_UNAUTHORIZED, "Authentication token is required");
            return;
        }
        AuthenticatedUser user = jwtTokenService.verify(header.substring(7)).orElse(null);
        if (user == null) {
            writeError(response, HttpServletResponse.SC_UNAUTHORIZED, "Token is invalid or expired");
            return;
        }
        if (!hasRequiredRole(request.getRequestURI(), user)) {
            writeError(response, HttpServletResponse.SC_FORBIDDEN, "Your role is not permitted to access this resource");
            return;
        }
        request.setAttribute(REQUEST_USER_ATTRIBUTE, user);
        chain.doFilter(request, response);
    }

    private boolean hasRequiredRole(String path, AuthenticatedUser user) {
        if (path.startsWith("/api/resume/") || path.startsWith("/api/candidate/") || path.startsWith("/api/recruit/")) {
            return user.hasAnyRole("hr", "admin");
        }
        if (path.startsWith("/api/dashboard/") || path.startsWith("/api/interview/")
                || path.startsWith("/api/workflow/pending") || path.startsWith("/api/workflow/approve")) {
            return user.hasAnyRole("hr", "manager", "admin");
        }
        return true;
    }

    private void writeError(HttpServletResponse response, int status, String message) throws IOException {
        response.setStatus(status);
        response.setContentType("application/json;charset=UTF-8");
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("code", status);
        body.put("message", message);
        body.put("data", null);
        objectMapper.writeValue(response.getWriter(), body);
    }
}
