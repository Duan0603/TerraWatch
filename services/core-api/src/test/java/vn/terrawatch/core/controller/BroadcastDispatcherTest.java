package vn.terrawatch.core.controller;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpMethod;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import vn.terrawatch.core.client.FcmSender;
import vn.terrawatch.core.client.SmsSender;
import vn.terrawatch.core.repository.BroadcastRepository;
import vn.terrawatch.core.repository.BroadcastRepository.Recipient;
import vn.terrawatch.core.repository.BroadcastRepository.SmsRecipient;
import vn.terrawatch.core.repository.DeviceTokenRepository;
import vn.terrawatch.core.service.BroadcastDispatcher;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.IntStream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** Story 4.48: resend, restart, revoke and expiry of delivery tasks. Sends run on the calling thread (alerts.workers=0) except in the last test. */
class BroadcastDispatcherTest extends FlowTestBase {
    private static final String BROADCAST = "/api/v1/notifications/broadcast";
    @Autowired BroadcastDispatcher dispatcher;
    @Autowired BroadcastRepository broadcasts;
    @Autowired DeviceTokenRepository devices;

    /** One order to one new phone with this token, and to its number 0912345678 when withSms. */
    private JsonNode order(Acct admin, String tok, boolean withSms) throws Exception {
        int area = seedArea();
        subscribe(account("citizen", "Resend", "0912345678"), area, tok, withSms);
        return read(call(HttpMethod.POST, BROADCAST, admin, Map.of("riskLevel", "high", "incidentPhase", "during_incident", "areaId", area)).andExpect(status().isOk()));
    }

    /** "status attempts seconds-to-next-attempt error" of the delivery to this token; "-" = nothing scheduled. */
    private String task(String tok) {
        return jdbc.queryForObject("""
            SELECT status || ' ' || attempts || ' ' || COALESCE(round(extract(epoch FROM next_attempt_at - now()))::text, '-') || ' ' || COALESCE(error_message, '')
            FROM core_schema.alert_deliveries WHERE fcm_token = ?""", String.class, tok);
    }

    private void makeDue(JsonNode answer) {
        jdbc.update("UPDATE core_schema.alert_deliveries SET next_attempt_at = now() WHERE status = 'pending' AND broadcast_id = CAST(? AS uuid)",
            answer.get("broadcast_id").asText());
    }

    @Test
    void aTemporaryFailureIsSentAgainAndTheSuccessIsCountedOnce() throws Exception {
        when(fcm.send(eq("tok-again"), any())).thenReturn(FcmSender.Result.retry("FCM 503"), FcmSender.Result.sent());
        JsonNode answer = order(account("admin"), "tok-again", false);
        assertThat(task("tok-again")).isEqualTo("pending 1 30 FCM 503");
        assertThat(counts(answer)).isEqualTo("push 0/0 sms 0/0"); // still open, so neither sent nor failed

        dispatcher.tick(); // not due yet
        verify(fcm, times(1)).send(eq("tok-again"), any());
        makeDue(answer);
        dispatcher.tick();
        dispatcher.tick();

        verify(fcm, times(2)).send(eq("tok-again"), any());
        assertThat(task("tok-again")).isEqualTo("sent 2 - ");
        assertThat(counts(answer)).isEqualTo("push 1/0 sms 0/0");
    }

    @Test
    void afterFourAttemptsTheTaskFailsWithTheLastReason() throws Exception {
        when(sms.send(anyString(), anyString())).thenReturn(SmsSender.Result.retry("eSMS HTTP 503"));
        when(fcm.send(eq("tok-four"), any())).thenReturn(FcmSender.Result.retry("FCM 503"));
        JsonNode answer = order(account("admin"), "tok-four", true);
        for (String waiting : List.of("pending 1 30 FCM 503", "pending 2 120 FCM 503", "pending 3 600 FCM 503")) {
            assertThat(task("tok-four")).isEqualTo(waiting);
            makeDue(answer);
            dispatcher.tick();
        }
        assertThat(task("tok-four")).isEqualTo("failed 4 - FCM 503");
        assertThat(counts(answer)).isEqualTo("push 0/1 sms 0/1");
        dispatcher.tick();
        verify(fcm, times(4)).send(eq("tok-four"), any());
        // every attempt carries the stored text, the one the admin saw
        verify(sms, times(4)).send("0912345678", answer.at("/payload/sms_body").asText());
    }

    @Test
    void aPermanentFailureIsSentOnce() throws Exception {
        when(fcm.send(eq("tok-perm"), any())).thenReturn(FcmSender.Result.failed("FCM 400"));
        JsonNode answer = order(account("admin"), "tok-perm", false);
        dispatcher.tick();
        assertThat(task("tok-perm")).isEqualTo("failed 1 - FCM 400");
        assertThat(counts(answer)).isEqualTo("push 0/1 sms 0/0");
        verify(fcm, times(1)).send(eq("tok-perm"), any());
    }

    @Test
    void revokingEndsTheWaitingResend() throws Exception {
        when(fcm.send(eq("tok-rev"), any())).thenReturn(FcmSender.Result.retry("FCM 503"));
        Acct admin = account("admin");
        JsonNode answer = order(admin, "tok-rev", true);

        call(HttpMethod.POST, BROADCAST + "/" + answer.get("broadcast_id").asText() + "/revoke", admin, null).andExpect(status().isNoContent());

        assertThat(task("tok-rev")).isEqualTo("failed 1 - Lệnh đã thu hồi");
        assertThat(counts(answer)).isEqualTo("push 0/1 sms 1/0"); // the SMS that went out stays counted as sent
        dispatcher.tick();
        verify(fcm, times(1)).send(eq("tok-rev"), any());
    }

    @Test
    void anExpiredOrderIsNotSentAgain() throws Exception {
        when(fcm.send(eq("tok-exp"), any())).thenReturn(FcmSender.Result.retry("FCM 503"));
        JsonNode answer = order(account("admin"), "tok-exp", false);
        jdbc.update("UPDATE core_schema.alert_broadcasts SET valid_until = now() - interval '1 minute' WHERE broadcast_id = CAST(? AS uuid)",
            answer.get("broadcast_id").asText());
        makeDue(answer);
        dispatcher.start(); // a worker that is faster than the tick does not take it either
        dispatcher.tick();
        assertThat(task("tok-exp")).isEqualTo("failed 1 - Lệnh đã hết hiệu lực");
        assertThat(counts(answer)).isEqualTo("push 0/1 sms 0/0");
        verify(fcm, times(1)).send(eq("tok-exp"), any());
    }

    @Test
    void afterARestartUnsentTasksGoOutAndATaskInFlightIsNeverSentAgain() {
        UUID citizen = account("citizen").id();
        UUID id = broadcasts.store(account("admin").id(), "T", "M", "S", "high", seedArea(), OffsetDateTime.now().plusHours(1), null, null,
            "during_incident", List.of(new Recipient(citizen, "tok-flight"), new Recipient(citizen, "tok-unsent")), List.of());
        jdbc.update("UPDATE core_schema.alert_deliveries SET attempts = 1, next_attempt_at = NULL, sent_at = now() - interval '4 minutes' WHERE fcm_token = 'tok-flight'");

        dispatcher.tick();
        assertThat(task("tok-unsent")).isEqualTo("sent 1 - ");
        assertThat(task("tok-flight")).isEqualTo("pending 1 - "); // could still be running

        jdbc.update("UPDATE core_schema.alert_deliveries SET sent_at = now() - interval '6 minutes' WHERE fcm_token = 'tok-flight'");
        dispatcher.tick();
        String closed = "failed 1 - Không rõ kết quả (dịch vụ dừng khi đang gửi)";
        assertThat(task("tok-flight")).isEqualTo(closed);
        verify(fcm, never()).send(eq("tok-flight"), any());

        // a very late answer changes neither the closed task nor the counts
        UUID late = jdbc.queryForObject("SELECT delivery_id FROM core_schema.alert_deliveries WHERE fcm_token = 'tok-flight'", UUID.class);
        broadcasts.finish(late, true, null, null);
        broadcasts.retryLater(late, 30, "late");
        assertThat(task("tok-flight")).isEqualTo(closed);
        assertThat(jdbc.queryForMap("SELECT successful_deliveries AS ok, failed_deliveries AS bad FROM core_schema.alert_broadcasts WHERE broadcast_id = ?", id))
            .containsEntry("ok", 1).containsEntry("bad", 1);
    }

    @Test
    @Transactional(propagation = Propagation.NOT_SUPPORTED) // other threads only see committed rows
    void fourWorkersSendEachOf200MessagesExactlyOnceAndTheCountsEqualTheRows() throws Exception {
        Map<String, Integer> sends = new ConcurrentHashMap<>();
        when(fcm.send(anyString(), any())).thenAnswer(i -> {
            String to = i.getArgument(0);
            sends.merge(to, 1, Integer::sum);
            return to.endsWith("7") ? FcmSender.Result.failed("FCM 400") : FcmSender.Result.sent();
        });
        when(sms.send(anyString(), anyString())).thenAnswer(i -> {
            sends.merge(i.getArgument(0), 1, Integer::sum);
            return SmsSender.Result.sent("SID");
        });
        BroadcastDispatcher threads = new BroadcastDispatcher(broadcasts, devices, fcm, sms, hub, 4);
        int area = seedArea();
        UUID id = null;
        try {
            id = broadcasts.store(null, "T", "M", "S", "high", area, OffsetDateTime.now().plusHours(1), null, null, "during_incident",
                IntStream.range(0, 100).mapToObj(i -> new Recipient(null, "tok-many-" + i)).toList(),
                IntStream.range(0, 100).mapToObj(i -> new SmsRecipient(null, "0900000" + (100 + i))).toList());
            threads.start();
            for (int i = 0; i < 300 && count("SELECT count(*) FROM core_schema.alert_deliveries WHERE broadcast_id = ? AND status = 'pending'", id) > 0; i++) {
                threads.tick();
                Thread.sleep(50);
            }
            assertThat(sends).hasSize(200).allSatisfy((to, n) -> assertThat(n).as(to).isEqualTo(1));
            assertThat(jdbc.queryForObject("""
                SELECT format('%s/%s %s/%s', successful_deliveries, failed_deliveries, successful_sms, failed_sms)
                FROM core_schema.alert_broadcasts WHERE broadcast_id = ?""", String.class, id)).isEqualTo("90/10 100/0");
            assertThat(count("SELECT count(*) FROM core_schema.alert_deliveries WHERE broadcast_id = ? AND status = 'failed'", id)).isEqualTo(10);
        } finally {
            ReflectionTestUtils.invokeMethod(threads, "stop");
            jdbc.update("DELETE FROM core_schema.alert_broadcasts WHERE broadcast_id = ?", id); // its deliveries go with it
            jdbc.update("DELETE FROM gis_schema.monitoring_areas WHERE area_id = ?", area);
        }
    }
}
