package vn.terrawatch.core.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.MockMvcPrint;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.transaction.annotation.Transactional;
import vn.terrawatch.core.client.FcmSender;
import vn.terrawatch.core.client.SmsSender;

import java.util.List;
import java.util.UUID;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.BeforeEach;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc(print = MockMvcPrint.NONE)
@Transactional
class PushAlertsApiTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate jdbc;
    @PersistenceContext EntityManager entityManager;
    @MockBean FcmSender fcm;
    @MockBean SmsSender sms;

    @BeforeEach
    void stubSms() {
        when(sms.send(anyString(), anyString())).thenReturn(SmsSender.Result.sent("MOCK_SID"));
    }

    private ResultActions call(HttpMethod method, String path, String token, Object body) throws Exception {
        MockHttpServletRequestBuilder builder = request(method, path);
        if (token != null) builder.header("Authorization", "Bearer " + token);
        if (body != null) builder.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        return mvc.perform(builder);
    }

    private String register(String email) throws Exception {
        String body = call(HttpMethod.POST, "/api/v1/auth/register", null,
            Map.of("fullName", "Push Test", "email", email, "password", "secret123"))
            .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return json.readTree(body).get("token").asText();
    }

    private String admin() throws Exception {
        register("admin@push-test.example");
        jdbc.update("UPDATE core_schema.users SET role = CAST('admin' AS core_schema.user_role) WHERE email = 'admin@push-test.example'");
        entityManager.clear();
        String body = call(HttpMethod.POST, "/api/v1/auth/login", null, Map.of("email", "admin@push-test.example", "password", "secret123"))
            .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return json.readTree(body).get("token").asText();
    }

    private String admin2() throws Exception {
        register("admin2@push-test.example");
        jdbc.update("UPDATE core_schema.users SET role = CAST('admin' AS core_schema.user_role) WHERE email = 'admin2@push-test.example'");
        entityManager.clear();
        String body = call(HttpMethod.POST, "/api/v1/auth/login", null, Map.of("email", "admin2@push-test.example", "password", "secret123"))
            .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return json.readTree(body).get("token").asText();
    }

    /** A citizen with a registered phone and (optionally) a subscription. */
    private String citizen(String email, String fcmToken, Integer areaId, List<String> channels) throws Exception {
        String token = register(email);
        call(HttpMethod.POST, "/api/v1/alerts/devices/register", token, Map.of("fcmToken", fcmToken, "deviceType", "android"))
            .andExpect(status().isNoContent());
        if (areaId != null) {
            call(HttpMethod.POST, "/api/v1/alerts/subscriptions", token, Map.of("areaId", areaId, "alertChannels", channels, "phoneNumber", "0912345678"))
                .andExpect(status().isOk());
        }
        return token;
    }

    private JsonNode broadcast(String adminToken, Map<String, Object> body) throws Exception {
        return json.readTree(call(HttpMethod.POST, "/api/v1/notifications/broadcast", adminToken, body)
            .andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    private int owners(String fcmToken) {
        return jdbc.queryForObject("SELECT count(*) FROM core_schema.device_tokens WHERE fcm_token = ?", Integer.class, fcmToken);
    }

    @Test
    void deviceTokenBelongsToTheLastAccountThatRegisteredIt() throws Exception {
        String a = register("a@push-test.example");
        String b = register("b@push-test.example");
        call(HttpMethod.POST, "/api/v1/alerts/devices/register", a, Map.of("fcmToken", "phone-1")).andExpect(status().isNoContent());
        call(HttpMethod.POST, "/api/v1/alerts/devices/register", b, Map.of("fcmToken", "phone-1")).andExpect(status().isNoContent());
        assertEquals(1, owners("phone-1"), "only one owner per token");
    }

    @Test
    void adminBroadcastsToSubscribedCitizensViaFcm() throws Exception {
        when(fcm.send(anyString(), any())).thenReturn(FcmSender.Result.sent());
        citizen("sub@push-test.example", "t-sub", 1, List.of("PUSH"));
        String admin = admin();

        JsonNode result = broadcast(admin, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1));

        assertEquals("QUEUED", result.get("status").asText());
        assertEquals("push 1/0 sms 0/0", jdbc.queryForObject("SELECT format('push %s/%s sms %s/%s', successful_deliveries, failed_deliveries, successful_sms, failed_sms) FROM core_schema.alert_broadcasts", String.class));
        assertNotNull(result.get("broadcast_id"));
        assertEquals(1, jdbc.queryForObject("SELECT count(*) FROM core_schema.alert_broadcasts", Integer.class));
        assertEquals(1, jdbc.queryForObject("SELECT count(*) FROM core_schema.alert_deliveries", Integer.class));
    }

    private UUID forecastRun(String review, String validUntil) {
        jdbc.update("""
            INSERT INTO gis_schema.spatial_assessment_units (unit_id, admin_province, admin_district, geom)
            VALUES ('PUSH_U1', 'Lao Cai', 'Bat Xat', ST_GeomFromText('POLYGON((103.9 22.5, 104.0 22.5, 104.0 22.6, 103.9 22.6, 103.9 22.5))', 4326))
            """);
        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO core_schema.forecast_runs (run_id, unit_id, issued_at, valid_from, valid_until, availability, probability,
                hazard_level, model_version, threshold_version, review_status, is_active)
            VALUES (?, 'PUSH_U1', now(), now() - interval '1 hour', now() + CAST(? AS interval), 'available', 0.8, 'high', 'm', 't',
                CAST(? AS core_schema.forecast_review_status), TRUE)
            """, id, validUntil, review);
        return id;
    }

    @Test
    void broadcastCitingAnApprovedForecastStoresTheRunAndItsValidity() throws Exception {
        when(fcm.send(anyString(), any())).thenReturn(FcmSender.Result.sent());
        citizen("run@push-test.example", "t-run", 1, List.of("PUSH"));
        UUID run = forecastRun("approved", "10 hours");

        broadcast(admin(), Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1, "runId", run.toString()));

        assertEquals(run, jdbc.queryForObject("SELECT run_id FROM core_schema.alert_broadcasts", UUID.class));
        Integer hours = jdbc.queryForObject("SELECT round(extract(epoch FROM (valid_until - now())) / 3600)::int FROM core_schema.alert_broadcasts", Integer.class);
        assertEquals(10, hours, "validity follows the forecast, not the default 24h");
    }

    @Test
    void broadcastCannotCiteAPendingOrExpiredForecast() throws Exception {
        citizen("run2@push-test.example", "t-run2", 1, List.of("PUSH"));
        String admin = admin();
        for (UUID run : List.of(forecastRun("pending", "10 hours"))) {
            call(HttpMethod.POST, "/api/v1/notifications/broadcast", admin, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1, "runId", run.toString()))
                .andExpect(status().isConflict());
        }
        UUID expired = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO core_schema.forecast_runs (run_id, unit_id, issued_at, valid_from, valid_until, availability, hazard_level,
                model_version, threshold_version, review_status, is_active)
            VALUES (?, 'PUSH_U1', now() - interval '30 hours', now() - interval '30 hours', now() - interval '6 hours', 'available', 'high',
                'm', 't', CAST('approved' AS core_schema.forecast_review_status), TRUE)
            """, expired);
        call(HttpMethod.POST, "/api/v1/notifications/broadcast", admin, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1, "runId", expired.toString()))
            .andExpect(status().isConflict());
        verifyNoInteractions(fcm);
        assertEquals(0, jdbc.queryForObject("SELECT count(*) FROM core_schema.alert_broadcasts", Integer.class));
    }

    @Test
    void noRecipientsDoesNotCreateBroadcastRow() throws Exception {
        String admin = admin();
        JsonNode result = broadcast(admin, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1));
        assertEquals("NO_RECIPIENTS", result.get("status").asText());
        assertEquals(0, result.get("recipients_estimated").asInt());
        // Story 4.49: an unknown area is a 404, not "nobody to reach"
        call(HttpMethod.POST, "/api/v1/notifications/broadcast", admin, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 99999))
            .andExpect(status().isNotFound());
        verifyNoInteractions(fcm);
        assertEquals(0, jdbc.queryForObject("SELECT count(*) FROM core_schema.alert_broadcasts", Integer.class));
    }

    @Test
    void broadcastNeedsAnAdminAndAKnownRiskLevel() throws Exception {
        String citizen = register("plain@push-test.example");
        call(HttpMethod.POST, "/api/v1/notifications/broadcast", citizen, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1)).andExpect(status().isForbidden());
        call(HttpMethod.POST, "/api/v1/notifications/broadcast", null, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1)).andExpect(status().isUnauthorized());
        call(HttpMethod.POST, "/api/v1/notifications/broadcast", admin(), Map.of("riskLevel", "apocalypse", "incidentPhase", "during_incident", "areaId", 1)).andExpect(status().isBadRequest());
        call(HttpMethod.POST, "/api/v1/notifications/broadcast", admin2(), Map.of("areaId", 1)).andExpect(status().isBadRequest());
    }

    @Test
    void aFailedPushIsReportedAsFailedForgottenWhenUnregisteredAndStillResyncable() throws Exception {
        when(fcm.send(eq("t-dead"), any())).thenReturn(FcmSender.Result.unregisteredToken("FCM 404: UNREGISTERED"));
        String user = citizen("dead@push-test.example", "t-dead", 1, List.of("PUSH"));

        JsonNode result = broadcast(admin(), Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1));

        assertEquals("push 0/1 sms 0/0", jdbc.queryForObject("SELECT format('push %s/%s sms %s/%s', successful_deliveries, failed_deliveries, successful_sms, failed_sms) FROM core_schema.alert_broadcasts", String.class));
        assertTrue(jdbc.queryForObject("SELECT error_message FROM core_schema.alert_deliveries", String.class).contains("UNREGISTERED"));
        assertEquals(0, owners("t-dead"), "an unregistered token is dropped");
        assertEquals("failed", jdbc.queryForObject("SELECT status::text FROM core_schema.alert_deliveries", String.class));
        // the citizen never got the push but can still fetch the alert on the next resync
        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", user, null)
            .andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(1))
            .andExpect(jsonPath("$[0].broadcastId").value(result.get("broadcast_id").asText()));
    }

    @Test
    void aWebOnlySubscriberIsARecipientAndSeesTheAlertInTheInboxUntilTheyUnfollow() throws Exception {
        String webOnly = register("webonly@push-test.example"); // follows area 1 in the app, no phone registered
        String sub = json.readTree(call(HttpMethod.POST, "/api/v1/alerts/subscriptions", webOnly, Map.of("areaId", 1, "alertChannels", List.of("PUSH")))
            .andExpect(status().isOk()).andReturn().getResponse().getContentAsString()).get("subscriptionId").asText();

        JsonNode result = broadcast(admin(), Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1, "message", "Web inbox"));

        assertEquals("DISPATCHED", result.get("status").asText());
        assertEquals(1, result.get("app_subscribers").asInt());
        assertEquals(0, result.get("devices").asInt());
        verifyNoInteractions(fcm);
        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", webOnly, null)
            .andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(1))
            .andExpect(jsonPath("$[0].broadcastId").value(result.get("broadcast_id").asText()))
            .andExpect(jsonPath("$[0].message").value("Web inbox"));

        call(HttpMethod.DELETE, "/api/v1/alerts/subscriptions/" + sub, webOnly, null).andExpect(status().isNoContent());
        entityManager.flush(); // one test transaction: write the JPA delete before the JDBC inbox query reads it
        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", webOnly, null).andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void resyncShowsOwnBroadcastsWithValidityRevocationAndExpiry() throws Exception {
        when(fcm.send(anyString(), any())).thenReturn(FcmSender.Result.sent());
        String user = citizen("sync@push-test.example", "t-sync", 1, List.of("PUSH"));
        String stranger = register("stranger@push-test.example");
        String admin = admin();
        JsonNode first = broadcast(admin, Map.of("riskLevel", "extreme", "incidentPhase", "during_incident", "areaId", 1, "message", "Evacuate"));
        String id = first.get("broadcast_id").asText();

        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", user, null)
            .andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(1))
            .andExpect(jsonPath("$[0].broadcastId").value(id))
            .andExpect(jsonPath("$[0].severity").value("extreme"))
            .andExpect(jsonPath("$[0].message").value("Evacuate"))
            .andExpect(jsonPath("$[0].areaName").isNotEmpty())
            .andExpect(jsonPath("$[0].status").value("active"))
            .andExpect(jsonPath("$[0].expired").value(false))
            .andExpect(jsonPath("$[0].issuedAt").isNotEmpty())
            .andExpect(jsonPath("$[0].validUntil").isNotEmpty());
        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", stranger, null).andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(0));

        jdbc.update("UPDATE core_schema.alert_broadcasts SET valid_until = CURRENT_TIMESTAMP - INTERVAL '1 minute' WHERE broadcast_id = CAST(? AS uuid)", id);
        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", user, null).andExpect(jsonPath("$[0].expired").value(true));

        call(HttpMethod.POST, "/api/v1/notifications/broadcast/" + id + "/revoke", user, null).andExpect(status().isForbidden());
        call(HttpMethod.POST, "/api/v1/notifications/broadcast/" + id + "/revoke", admin, null).andExpect(status().isNoContent());
        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", user, null).andExpect(jsonPath("$[0].status").value("revoked"));
        call(HttpMethod.POST, "/api/v1/notifications/broadcast/" + id + "/revoke", admin, null).andExpect(status().isNotFound());

        // older than 7 days is no longer part of the resync
        jdbc.update("UPDATE core_schema.alert_broadcasts SET broadcast_time = CURRENT_TIMESTAMP - INTERVAL '8 days' WHERE broadcast_id = CAST(? AS uuid)", id);
        call(HttpMethod.GET, "/api/v1/alerts/broadcasts", user, null).andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void duplicateBroadcastEventIdReturnsConflict() throws Exception {
        when(fcm.send(anyString(), any())).thenReturn(FcmSender.Result.sent());
        citizen("dedup@push-test.example", "t-dedup", 1, List.of("PUSH"));
        String admin = admin();

        call(HttpMethod.POST, "/api/v1/notifications/broadcast", admin, Map.of("eventId", "EVT-UNIQUE-1", "riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1))
            .andExpect(status().isOk());
        // Duplicate eventId -> 409 Conflict
        call(HttpMethod.POST, "/api/v1/notifications/broadcast", admin, Map.of("eventId", "EVT-UNIQUE-1", "riskLevel", "high", "incidentPhase", "during_incident", "areaId", 1))
            .andExpect(status().isConflict());
    }

    @Test
    void invalidDeviceTokenRequestReturnsStandardBadRequest() throws Exception {
        String token = register("badtoken@push-test.example");
        call(HttpMethod.POST, "/api/v1/alerts/devices/register", token, Map.of("fcmToken", "  "))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.message").value("Invalid request"));
    }
}

