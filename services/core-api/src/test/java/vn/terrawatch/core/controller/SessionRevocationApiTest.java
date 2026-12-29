package vn.terrawatch.core.controller;

import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpMethod;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** Story 4.50: a password change or reset ends older sessions; CORS answers only listed origins. */
class SessionRevocationApiTest extends FlowTestBase {
    @Value("${jwt.secret}") String secret;

    /** A token of this account issued 5 s ago: iat has whole seconds, so it must be clearly older than the change. */
    private Acct older(Acct a) {
        Instant at = Instant.now().minusSeconds(5);
        String token = Jwts.builder().subject(a.id().toString())
            .claim("email", a.user().getEmail()).claim("role", a.user().getRole())
            .issuedAt(Date.from(at)).expiration(Date.from(at.plusSeconds(3600)))
            .signWith(Keys.hmacShaKeyFor(secret.getBytes(StandardCharsets.UTF_8))).compact();
        return new Acct(a.user(), token);
    }

    private void me(Acct as, int expected) throws Exception {
        call(HttpMethod.GET, "/api/v1/auth/me", as, null).andExpect(status().is(expected));
    }

    @Test
    void changingThePasswordEndsOlderTokensAndReturnsAFreshOne() throws Exception {
        Acct old = older(account("citizen"));
        me(old, 200);
        var body = read(call(HttpMethod.PUT, "/api/v1/auth/password", old,
            Map.of("currentPassword", "secret123", "newPassword", "newsecret1")).andExpect(status().isOk()));
        me(old, 401);
        me(new Acct(old.user(), body.get("token").asText()), 200);
    }

    @Test
    void phoneResetEndsOlderTokens() throws Exception {
        Acct old = older(account("citizen", "Reset Phone", "+84901234567"));
        when(verifier.verifyPhoneToken("phone-ok")).thenReturn("+84901234567");
        call(HttpMethod.POST, "/api/v1/auth/password-reset", null, Map.of("email", old.user().getEmail(),
            "phoneNumber", "+84901234567", "phoneToken", "phone-ok", "newPassword", "newsecret1")).andExpect(status().isNoContent());
        me(old, 401);
    }

    @Test
    void emailResetEndsOlderTokens() throws Exception {
        Acct old = older(account("citizen"));
        String email = old.user().getEmail();
        when(mailer.configured()).thenReturn(true);
        call(HttpMethod.POST, "/api/v1/auth/password-reset/email/request", null, Map.of("email", email)).andExpect(status().isOk());
        ArgumentCaptor<String> code = ArgumentCaptor.forClass(String.class);
        verify(mailer).sendCode(eq(email), anyString(), code.capture(), anyInt());
        String resetToken = read(call(HttpMethod.POST, "/api/v1/auth/password-reset/email/verify", null,
            Map.of("email", email, "code", code.getValue())).andExpect(status().isOk())).get("resetToken").asText();
        call(HttpMethod.POST, "/api/v1/auth/password-reset/email/complete", null,
            Map.of("email", email, "resetToken", resetToken, "newPassword", "newsecret1")).andExpect(status().isNoContent());
        me(old, 401);
    }

    @Test
    void anAccountThatNeverChangedItsPasswordKeepsItsTokens() throws Exception {
        Acct old = older(account("citizen"));
        assertThat(jdbc.queryForObject("SELECT password_changed_at FROM core_schema.users WHERE user_id = ?",
            Object.class, old.id())).isNull();
        me(old, 200);
    }

    @Test
    void corsAnswersOnlyListedOriginsAndNeverAllowsCredentials() throws Exception {
        mvc.perform(options("/api/v1/auth/login").header("Origin", "http://localhost:5173")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(header().string("Access-Control-Allow-Origin", "http://localhost:5173"))
            .andExpect(header().doesNotExist("Access-Control-Allow-Credentials"));
        mvc.perform(options("/api/v1/auth/login").header("Origin", "https://evil.example")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }
}
