package com.hragent.auth;

import jakarta.servlet.http.HttpServletRequest;

/** Controller helper for binding business operations to the JWT identity. */
public final class CurrentUser {
    private CurrentUser() { }

    public static AuthenticatedUser require(HttpServletRequest request) {
        Object value = request.getAttribute(ApiAuthenticationFilter.REQUEST_USER_ATTRIBUTE);
        if (value instanceof AuthenticatedUser user) return user;
        throw new SecurityException("Authentication is required");
    }

    public static void requireSelfOrPrivileged(HttpServletRequest request, Long requestedUserId) {
        AuthenticatedUser user = require(request);
        if (!user.id().equals(requestedUserId) && !user.hasAnyRole("hr", "manager", "admin")) {
            throw new SecurityException("You may only access your own records");
        }
    }
}
