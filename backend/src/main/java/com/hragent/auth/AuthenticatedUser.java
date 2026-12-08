package com.hragent.auth;

/** The authenticated identity extracted from a signed JWT. */
public record AuthenticatedUser(Long id, String username, String role) {
    public boolean hasAnyRole(String... roles) {
        for (String expected : roles) {
            if (expected.equalsIgnoreCase(role)) return true;
        }
        return false;
    }
}
