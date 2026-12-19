package vn.terrawatch.core.service;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.web.server.ResponseStatusException;
import vn.terrawatch.core.dto.BroadcastAlertRequest;
import vn.terrawatch.core.dto.BroadcastPreview;
import vn.terrawatch.core.repository.BroadcastRepository;
import vn.terrawatch.core.repository.BroadcastRepository.Area;
import vn.terrawatch.core.repository.BroadcastRepository.Recipient;
import vn.terrawatch.core.repository.BroadcastRepository.RunRef;
import vn.terrawatch.core.repository.BroadcastRepository.SmsRecipient;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

/** Unit tests: the repository and the dispatcher are mocked, so nothing is sent and no database is needed. */
class NotificationServiceTest {
    private final BroadcastRepository broadcasts = mock(BroadcastRepository.class);
    private final BroadcastDispatcher dispatcher = mock(BroadcastDispatcher.class);
    private final NotificationService service = new NotificationService(broadcasts, dispatcher, "113");
    private final UUID sender = UUID.randomUUID();
    private final UUID broadcastId = UUID.randomUUID();

    private static BroadcastAlertRequest req(String event, String risk, Integer areaId, String runId, String phase) {
        return new BroadcastAlertRequest(event, risk, null, areaId, runId, phase);
    }

    private static void assertStatus(Runnable action, int status) {
        assertThatThrownBy(action::run).isInstanceOfSatisfying(ResponseStatusException.class,
            e -> assertThat(e.getStatusCode().value()).isEqualTo(status));
    }

    @BeforeEach
    void stubs() {
        when(broadcasts.activeAreas()).thenReturn(List.of(new Area(1, "Mu Cang Chai"), new Area(2, "Sa Pa")));
        when(broadcasts.audience(any())).thenReturn(new int[]{0, 0, 0}); // no web/app-only followers unless a test says so
        when(broadcasts.store(any(), anyString(), anyString(), anyString(), anyString(), anyInt(), any(), any(), any(), anyString(), any(), any()))
            .thenReturn(broadcastId);
    }

    private void nothingStored() {
        verify(broadcasts, never()).store(any(), any(), any(), any(), any(), anyInt(), any(), any(), any(), any(), any(), any());
    }

    private void recipients(int areaId, int push, int smsCount) {
        List<Recipient> r = new java.util.ArrayList<>();
        for (int i = 0; i < push; i++) r.add(new Recipient(UUID.randomUUID(), "tok" + i));
        List<SmsRecipient> s = new java.util.ArrayList<>();
        for (int i = 0; i < smsCount; i++) s.add(new SmsRecipient(UUID.randomUUID(), "090000000" + i));
        when(broadcasts.recipients(List.of(areaId))).thenReturn(r);
        when(broadcasts.smsRecipients(List.of(areaId))).thenReturn(s);
    }

    @Test
    void rejectsUnknownRiskLevelAndPhaseBeforeTouchingAnything() {
        assertStatus(() -> service.broadcastAlert(req("e", "catastrophic", 2, null, "during_incident"), sender), 400);
        assertStatus(() -> service.broadcastAlert(req("e", null, 2, null, "during_incident"), sender), 400);
        assertStatus(() -> service.broadcastAlert(req("e", "high", 2, null, "after_lunch"), sender), 400);
        nothingStored();
        verifyNoInteractions(dispatcher);
    }

    @Test
    void malformedRunIdIs400AndUncitableRunIs409() {
        assertStatus(() -> service.broadcastAlert(req("e", "high", 2, "not-a-uuid", "during_incident"), sender), 400);
        UUID run = UUID.randomUUID();
        when(broadcasts.citableRun(run)).thenReturn(Optional.empty());
        assertStatus(() -> service.broadcastAlert(req("e", "high", 2, run.toString(), "during_incident"), sender), 409);
        verifyNoInteractions(dispatcher);
    }

    @Test
    void missingAreaIdIs400UnknownOrInactiveAreaIs404AndNothingIsStoredOrSent() { // Story 4.49
        assertStatus(() -> service.broadcastAlert(req("e1", "high", null, null, "during_incident"), sender), 400);
        assertStatus(() -> service.broadcastAlert(req("e2", "high", 99, null, "during_incident"), sender), 404); // activeAreas() holds only 1 and 2
        verify(broadcasts, never()).recipients(any());
        nothingStored();
        verifyNoInteractions(dispatcher);
    }

    @Test
    void anActiveAreaWithoutRecipientsStoresAndSendsNothing() {
        recipients(2, 0, 0);
        var empty = service.broadcastAlert(req("e3", "HIGH", 2, null, "during_incident"), sender);
        assertThat(empty).containsEntry("status", "NO_RECIPIENTS").containsEntry("risk_level", "high");
        nothingStored();
        verifyNoInteractions(dispatcher);
    }

    @Test
    void onlyTheChosenAreaIsReachedAndStored() { // Story 4.49: no name matching, so "Sa Pa Town" is never pulled in
        when(broadcasts.activeAreas()).thenReturn(List.of(new Area(1, "Sa"), new Area(2, "Sa Pa"), new Area(3, "Sa Pa Town")));
        recipients(2, 1, 0);

        service.broadcastAlert(req("e", "high", 2, null, "during_incident"), sender);

        verify(broadcasts).recipients(List.of(2));
        verify(broadcasts).store(any(), anyString(), anyString(), anyString(), anyString(), eq(2), any(), any(), any(), anyString(), any(), any());
    }

    @Test
    void theOrderIsStoredWithItsRecipientsThenSentInTheBackground() { // Story 4.48
        recipients(1, 2, 1);

        Map<String, Object> out = service.broadcastAlert(req(" evt-1 ", "extreme", 1, null, "pre_incident"), sender);

        assertThat(out).containsEntry("status", "QUEUED").containsEntry("devices", 2).containsEntry("sms_recipients", 1)
            .containsEntry("incident_phase", "pre_incident").containsEntry("broadcast_id", broadcastId.toString())
            .doesNotContainKeys("sent", "failed", "first_error", "sms_sent", "sms_failed", "sms_first_error"); // not known yet
        assertThat(out.get("channels")).isEqualTo(List.of("FCM_PUSH", "SMS"));
        @SuppressWarnings("unchecked") Map<String, String> payload = (Map<String, String>) out.get("payload");
        assertThat(payload.get("title")).isEqualTo("CẢNH BÁO SẠT LỞ ĐẤT (MỨC CỰC NGUY HIỂM)");
        assertThat(payload.get("sms_body")).contains("113").contains("Mu Cang Chai");
        // trimmed event id is the idempotency key; no run cited so validity defaults to ~24h; the stored SMS is the answered one
        List<Recipient> push = broadcasts.recipients(List.of(1));
        List<SmsRecipient> numbers = broadcasts.smsRecipients(List.of(1));
        InOrder order = inOrder(broadcasts, dispatcher);
        order.verify(broadcasts).store(eq(sender), anyString(), anyString(), eq(payload.get("sms_body")), eq("extreme"), eq(1), any(OffsetDateTime.class),
            eq("evt-1"), isNull(), eq("pre_incident"), eq(push), eq(numbers));
        order.verify(dispatcher).start();
    }

    @Test
    void aWebInboxOnlyOrderIsDoneWhenItIsStored() {
        recipients(1, 0, 0);
        when(broadcasts.audience(any())).thenReturn(new int[]{1, 0, 0});
        assertThat(service.broadcastAlert(req("e", "high", 1, null, "during_incident"), sender)).containsEntry("status", "DISPATCHED");
        verifyNoInteractions(dispatcher);
    }

    @Test
    void duplicateEventIdIs409AndNothingIsSent() {
        recipients(1, 1, 1);
        when(broadcasts.store(any(), anyString(), anyString(), anyString(), anyString(), anyInt(), any(), any(), any(), anyString(), any(), any()))
            .thenThrow(new DuplicateKeyException("dup"));
        assertStatus(() -> service.broadcastAlert(req("e", "high", 1, null, "during_incident"), sender), 409);
        verifyNoInteractions(dispatcher);
    }

    @Test
    void citedRunSetsValidityAndRunReference() {
        UUID runId = UUID.randomUUID();
        OffsetDateTime until = OffsetDateTime.now().plusHours(5);
        RunRef run = new RunRef(runId, "U1", until);
        when(broadcasts.citableRun(runId)).thenReturn(Optional.of(run));
        recipients(1, 1, 0);
        service.broadcastAlert(req(null, "high", 1, " " + runId + " ", "during_incident"), sender);
        verify(broadcasts).store(eq(sender), anyString(), anyString(), anyString(), eq("high"), eq(1), eq(until), isNull(), eq(run), eq("during_incident"), any(), any());
    }

    @Test
    void blankMessageFallsBackToDefaultText() {
        recipients(1, 1, 0);
        var blank = new BroadcastAlertRequest("e", "high", "  ", 1, null, "during_incident");
        @SuppressWarnings("unchecked")
        Map<String, String> payload = (Map<String, String>) service.broadcastAlert(blank, sender).get("payload");
        assertThat(payload.get("body")).contains("di tản ngay");
        assertThat(payload.get("title")).isEqualTo("CẢNH BÁO SẠT LỞ ĐẤT KHẨN CẤP (MỨC CAO)");
        var low = new BroadcastAlertRequest("e1", "low", null, 1, null, "during_incident");
        @SuppressWarnings("unchecked")
        Map<String, String> calm = (Map<String, String>) service.broadcastAlert(low, sender).get("payload");
        assertThat(calm.get("title")).isEqualTo("CẢNH BÁO SẠT LỞ ĐẤT (MỨC THẤP)");
        assertThat(calm.get("body")).doesNotContain("di tản");
        var custom = new BroadcastAlertRequest("e2", "high", "Rời khỏi khu vực", 1, null, "during_incident");
        @SuppressWarnings("unchecked")
        Map<String, String> payload2 = (Map<String, String>) service.broadcastAlert(custom, sender).get("payload");
        assertThat(payload2.get("body")).isEqualTo("Rời khỏi khu vực");
    }

    @Test
    void historyLimitIsClampedToOneThroughFiveHundred() {
        service.history(0);
        service.history(10_000);
        service.history(25);
        verify(broadcasts).history(1);
        verify(broadcasts).history(500);
        verify(broadcasts).history(25);
    }

    @Test
    void previewReportsAudienceAndUnknownAreaIs404() {
        when(broadcasts.audience(List.of(2))).thenReturn(new int[]{4, 3, 2});
        assertThat(service.preview(2, null, null)).isEqualTo(new BroadcastPreview(2, "Sa Pa", 4, 3, 2, null));
        assertStatus(() -> service.preview(99, null, null), 404);
        verify(broadcasts, never()).audience(List.of(99));
    }

    @Test
    void revokeOfUnknownOrAlreadyRevokedBroadcastIs404() {
        UUID id = UUID.randomUUID();
        when(broadcasts.revoke(id)).thenReturn(true);
        service.revoke(id);
        UUID gone = UUID.randomUUID();
        when(broadcasts.revoke(gone)).thenReturn(false);
        assertStatus(() -> service.revoke(gone), 404);
    }
}
