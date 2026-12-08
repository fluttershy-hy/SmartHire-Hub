package com.hragent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.auth.JwtTokenService;
import com.hragent.entity.SysUser;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class JwtTokenServiceTests {

    @Test
    void issuedTokenCanBeVerifiedAndTamperingIsRejected() {
        JwtTokenService service = new JwtTokenService(new ObjectMapper(), "test-secret-that-is-long-enough-for-hmac", 3600);
        SysUser user = new SysUser();
        user.setId(3L);
        user.setUsername("hr");
        user.setRole("hr");

        String token = service.issue(user);
        assertEquals(3L, service.verify(token).orElseThrow().id());
        assertEquals("hr", service.verify(token).orElseThrow().role());
        assertTrue(service.verify(token + "x").isEmpty());
    }
}
