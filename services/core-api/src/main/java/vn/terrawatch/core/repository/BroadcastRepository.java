package vn.terrawatch.core.repository;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;
import vn.terrawatch.core.dto.AlertBroadcastResponse;
import vn.terrawatch.core.dto.BroadcastHistoryItem;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public class BroadcastRepository {
    public record Area(int id, String name) {}

    public record Recipient(UUID userId, String fcmToken) {}

    public record SmsRecipient(UUID userId, String phoneNumber) {}

    /** Story 4.48: one message to send now, with the stored text of its broadcast. */
    public record Task(UUID deliveryId, UUID broadcastId, String channel, String fcmToken, String phoneNumber, int attempts,
                       String title, String message, String smsBody, String severity, String areaName, Instant issuedAt, Instant validUntil) {}

    public record RunRef(UUID runId, String unitId, OffsetDateTime validUntil) {}

    /** Story 4.7: no FCM token here; a device token is a credential for pushing to that phone. */
    public record DeliveryItem(UUID deliveryId, UUID userId, String recipientName, String phoneNumber, String channel,
                               String status, String errorMessage, Instant sentAt) {}

    private final JdbcTemplate jdbc;

    public BroadcastRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Area> activeAreas() {
        return jdbc.query("SELECT area_id, name FROM gis_schema.monitoring_areas WHERE is_active ORDER BY area_id",
            (rs, i) -> new Area(rs.getInt("area_id"), rs.getString("name")));
    }

    /** Users with an active push subscription to any of the areas, one row per registered phone. */
    public List<Recipient> recipients(List<Integer> areaIds) {
        String in = String.join(",", areaIds.stream().map(a -> "?").toList());
        return jdbc.query("""
            SELECT DISTINCT t.user_id, t.fcm_token
            FROM core_schema.alert_subscriptions s
            JOIN core_schema.device_tokens t ON t.user_id = s.user_id
            WHERE s.is_active AND s.channel_push AND s.area_id IN (%s)
            """.formatted(in), (rs, i) -> new Recipient(rs.getObject("user_id", UUID.class), rs.getString("fcm_token")),
            areaIds.toArray());
    }

    /** Story 4.39: users with SMS subscription and a non-empty phone number. */
    public List<SmsRecipient> smsRecipients(List<Integer> areaIds) {
        String in = String.join(",", areaIds.stream().map(a -> "?").toList());
        return jdbc.query("""
            SELECT DISTINCT u.user_id, u.phone_number
            FROM core_schema.alert_subscriptions s
            JOIN core_schema.users u ON u.user_id = s.user_id
            WHERE s.is_active AND s.channel_sms AND u.phone_number IS NOT NULL AND u.phone_number != ''
              AND s.area_id IN (%s)
            """.formatted(in), (rs, i) -> new SmsRecipient(rs.getObject("user_id", UUID.class), rs.getString("phone_number")),
            areaIds.toArray());
    }

    /** The forecast a broadcast may cite: approved, active, available and not expired. */
    public Optional<RunRef> citableRun(UUID runId) {
        return jdbc.query("""
            SELECT run_id, unit_id, valid_until FROM core_schema.forecast_runs
            WHERE run_id = ? AND review_status = 'approved' AND is_active AND availability = 'available' AND valid_until > now()
            """, (rs, i) -> new RunRef(rs.getObject("run_id", UUID.class), rs.getString("unit_id"),
                rs.getObject("valid_until", OffsetDateTime.class)), runId).stream().findFirst();
    }

    /** Stores the broadcast and one waiting delivery task per phone and number: all of them or nothing. */
    @Transactional
    public UUID store(UUID senderId, String title, String message, String smsBody, String severity, int areaId,
                      OffsetDateTime validUntil, String idempotencyKey, RunRef run, String incidentPhase,
                      List<Recipient> push, List<SmsRecipient> sms) {
        UUID id = jdbc.queryForObject("""
            INSERT INTO core_schema.alert_broadcasts (sender_id, title, message, sms_body, severity, target_channel, area_id, valid_until,
                total_recipients, total_sms_recipients, idempotency_key, run_id, unit_id, incident_phase)
            VALUES (?, ?, ?, ?, CAST(? AS core_schema.risk_level), 'all', ?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING broadcast_id
            """, UUID.class,
            senderId, title, message, smsBody, severity, areaId, validUntil, push.size(), sms.size(), idempotencyKey,
            run == null ? null : run.runId(), run == null ? null : run.unitId(),
            incidentPhase);
        jdbc.batchUpdate("INSERT INTO core_schema.alert_deliveries (broadcast_id, user_id, fcm_token, channel, next_attempt_at) VALUES (?, ?, ?, 'app_push', now())",
            push.stream().map(r -> new Object[]{id, r.userId(), r.fcmToken()}).toList());
        jdbc.batchUpdate("INSERT INTO core_schema.alert_deliveries (broadcast_id, user_id, phone_number, channel, next_attempt_at) VALUES (?, ?, ?, 'sms', now())",
            sms.stream().map(r -> new Object[]{id, r.userId(), r.phoneNumber()}).toList());
        return id;
    }

    /** Marks one due task as being sent and returns it. A revoked or expired broadcast gives no tasks; push goes before SMS. */
    public Optional<Task> claimTask() {
        return jdbc.query("""
            WITH claimed AS (
                UPDATE core_schema.alert_deliveries SET attempts = attempts + 1, next_attempt_at = NULL, sent_at = now()
                WHERE delivery_id = (
                    SELECT d.delivery_id FROM core_schema.alert_deliveries d
                    JOIN core_schema.alert_broadcasts b ON b.broadcast_id = d.broadcast_id
                    WHERE d.status = 'pending' AND d.next_attempt_at <= now() AND b.status = 'active' AND b.valid_until > now()
                    ORDER BY d.channel, d.next_attempt_at
                    LIMIT 1 FOR UPDATE OF d SKIP LOCKED)
                RETURNING delivery_id, broadcast_id, channel, fcm_token, phone_number, attempts)
            SELECT c.*, b.title, b.message, b.sms_body, b.severity::text AS severity, b.broadcast_time, b.valid_until, a.name AS area_name
            FROM claimed c
            JOIN core_schema.alert_broadcasts b ON b.broadcast_id = c.broadcast_id
            LEFT JOIN gis_schema.monitoring_areas a ON a.area_id = b.area_id
            """, (rs, i) -> new Task(rs.getObject("delivery_id", UUID.class), rs.getObject("broadcast_id", UUID.class),
                rs.getString("channel"), rs.getString("fcm_token"), rs.getString("phone_number"), rs.getInt("attempts"),
                rs.getString("title"), rs.getString("message"), rs.getString("sms_body"), rs.getString("severity"), rs.getString("area_name"),
                rs.getObject("broadcast_time", OffsetDateTime.class).toInstant(),
                rs.getObject("valid_until", OffsetDateTime.class).toInstant())).stream().findFirst();
    }

    public boolean hasDueTask() {
        return jdbc.queryForObject("SELECT EXISTS (SELECT 1 FROM core_schema.alert_deliveries WHERE status = 'pending' AND next_attempt_at <= now())", Boolean.class);
    }

    public void retryLater(UUID deliveryId, int seconds, String error) {
        jdbc.update("""
            UPDATE core_schema.alert_deliveries SET next_attempt_at = now() + ? * INTERVAL '1 second', error_message = ?
            WHERE delivery_id = ? AND status = 'pending'
            """, seconds, error, deliveryId);
    }

    /** Adds the rows that "finished" ended to the counters of their broadcast, in the same statement: counts always equal the rows. */
    private static final String COUNT_FINISHED = """
        UPDATE core_schema.alert_broadcasts b
        SET successful_deliveries = b.successful_deliveries + f.push_sent, failed_deliveries = b.failed_deliveries + f.push_failed,
            successful_sms = b.successful_sms + f.sms_sent, failed_sms = b.failed_sms + f.sms_failed
        FROM (SELECT broadcast_id, count(*) FILTER (WHERE channel = 'app_push' AND status = 'sent') AS push_sent,
                     count(*) FILTER (WHERE channel = 'app_push' AND status = 'failed') AS push_failed,
                     count(*) FILTER (WHERE channel = 'sms' AND status = 'sent') AS sms_sent,
                     count(*) FILTER (WHERE channel = 'sms' AND status = 'failed') AS sms_failed
              FROM finished GROUP BY broadcast_id) f
        WHERE b.broadcast_id = f.broadcast_id
        """;

    /** Ends a task that is being sent. Does nothing when it was closed in the meantime. */
    public void finish(UUID deliveryId, boolean sent, String error, String providerMessageId) {
        jdbc.update("""
            WITH finished AS (
                UPDATE core_schema.alert_deliveries
                SET status = CAST(? AS core_schema.alert_delivery_status), error_message = ?, provider_message_id = ?
                WHERE delivery_id = ? AND status = 'pending'
                RETURNING broadcast_id, channel, status)
            """ + COUNT_FINISHED, sent ? "sent" : "failed", error, providerMessageId, deliveryId);
    }

    /**
     * Fails the waiting tasks of revoked and expired broadcasts, and the tasks whose sender died: an attempt ends well
     * within 5 minutes, and an unknown outcome is never sent again (nobody is alerted twice).
     * @return number of broadcasts that changed
     */
    public int closeUnsendable() {
        return jdbc.update("""
            WITH finished AS (
                UPDATE core_schema.alert_deliveries d SET status = 'failed', next_attempt_at = NULL, error_message = x.reason
                FROM (SELECT t.delivery_id, CASE WHEN t.next_attempt_at IS NULL THEN 'Không rõ kết quả (dịch vụ dừng khi đang gửi)'
                                                 WHEN b.status <> 'active' THEN 'Lệnh đã thu hồi'
                                                 ELSE 'Lệnh đã hết hiệu lực' END AS reason
                      FROM core_schema.alert_deliveries t
                      JOIN core_schema.alert_broadcasts b ON b.broadcast_id = t.broadcast_id
                      WHERE t.status = 'pending'
                        AND (t.next_attempt_at IS NOT NULL AND (b.status <> 'active' OR b.valid_until <= now())
                          OR t.next_attempt_at IS NULL AND t.attempts > 0 AND t.sent_at < now() - INTERVAL '5 minutes')
                      FOR UPDATE OF t SKIP LOCKED) x
                WHERE d.delivery_id = x.delivery_id
                RETURNING d.broadcast_id, d.channel, d.status)
            """ + COUNT_FINISHED);
    }

    /**
     * Broadcasts addressed to the user in the last 7 days, newest first, whether or not the push arrived: sent to one
     * of their phones or numbers, or to an area they follow in the app (the web/app inbox, no phone needed).
     */
    public List<AlertBroadcastResponse> forUser(UUID userId) {
        Instant now = Instant.now();
        return jdbc.query("""
            SELECT b.broadcast_id, b.title, b.message, b.severity::text AS severity, a.name AS area_name,
                   b.broadcast_time, b.valid_until, b.status
            FROM core_schema.alert_broadcasts b
            LEFT JOIN gis_schema.monitoring_areas a ON a.area_id = b.area_id
            WHERE b.broadcast_time > CURRENT_TIMESTAMP - INTERVAL '7 days'
              AND (EXISTS (SELECT 1 FROM core_schema.alert_deliveries d WHERE d.broadcast_id = b.broadcast_id AND d.user_id = ?)
                OR EXISTS (SELECT 1 FROM core_schema.alert_subscriptions s WHERE s.user_id = ? AND s.area_id = b.area_id
                           AND s.is_active AND s.channel_push))
            ORDER BY b.broadcast_time DESC
            """, (rs, i) -> {
                OffsetDateTime until = rs.getObject("valid_until", OffsetDateTime.class);
                return new AlertBroadcastResponse(rs.getString("broadcast_id"), rs.getString("title"), rs.getString("message"),
                    rs.getString("severity"), rs.getString("area_name"), rs.getObject("broadcast_time", OffsetDateTime.class).toInstant(),
                    until == null ? null : until.toInstant(), rs.getString("status"), until != null && !until.toInstant().isAfter(now));
            }, userId, userId);
    }

    /** Admin history, newest first. */
    public List<BroadcastHistoryItem> history(int limit) {
        return jdbc.query("""
            SELECT b.broadcast_id, b.broadcast_time, b.area_id, a.name AS area_name, b.severity::text AS severity, b.message,
                   u.full_name AS sender_name, b.run_id, b.total_recipients, b.successful_deliveries, b.failed_deliveries,
                   b.total_sms_recipients, b.successful_sms, b.failed_sms,
                   CASE WHEN b.status = 'active' AND b.valid_until <= now() THEN 'expired' ELSE b.status END AS status,
                   b.valid_until, b.revoked_at
            FROM core_schema.alert_broadcasts b
            LEFT JOIN gis_schema.monitoring_areas a ON a.area_id = b.area_id
            LEFT JOIN core_schema.users u ON u.user_id = b.sender_id
            ORDER BY b.broadcast_time DESC
            LIMIT ?
            """, (rs, i) -> {
                OffsetDateTime until = rs.getObject("valid_until", OffsetDateTime.class);
                OffsetDateTime revoked = rs.getObject("revoked_at", OffsetDateTime.class);
                return new BroadcastHistoryItem(rs.getString("broadcast_id"),
                    rs.getObject("broadcast_time", OffsetDateTime.class).toInstant(), (Integer) rs.getObject("area_id"),
                    rs.getString("area_name"), rs.getString("severity"), rs.getString("message"), rs.getString("sender_name"),
                    rs.getString("run_id"), rs.getInt("total_recipients"), rs.getInt("successful_deliveries"),
                    rs.getInt("failed_deliveries"), rs.getInt("total_sms_recipients"), rs.getInt("successful_sms"),
                    rs.getInt("failed_sms"), rs.getString("status"), until == null ? null : until.toInstant(),
                    revoked == null ? null : revoked.toInstant());
            }, limit);
    }

    /** Push subscribers + devices + SMS subscribers for preview. */
    public int[] audience(List<Integer> areaIds) {
        String in = String.join(",", areaIds.stream().map(a -> "?").toList());
        return jdbc.queryForObject("""
            SELECT
                COUNT(DISTINCT CASE WHEN s.channel_push THEN s.user_id END) AS push_subscribers,
                COUNT(DISTINCT CASE WHEN s.channel_push THEN t.fcm_token END) AS devices,
                COUNT(DISTINCT CASE WHEN s.channel_sms AND u.phone_number IS NOT NULL AND u.phone_number != '' THEN s.user_id END) AS sms_subscribers
            FROM core_schema.alert_subscriptions s
            LEFT JOIN core_schema.device_tokens t ON t.user_id = s.user_id
            LEFT JOIN core_schema.users u ON u.user_id = s.user_id
            WHERE s.is_active AND s.area_id IN (%s)
            """.formatted(in), (rs, i) -> new int[]{rs.getInt("push_subscribers"), rs.getInt("devices"), rs.getInt("sms_subscribers")},
            areaIds.toArray());
    }

    /** @return false when no active broadcast has that id */
    public boolean revoke(UUID broadcastId) {
        return jdbc.update("UPDATE core_schema.alert_broadcasts SET status = 'revoked', revoked_at = CURRENT_TIMESTAMP WHERE broadcast_id = ? AND status = 'active'", broadcastId) == 1;
    }

    /** Detailed list of recipients and outcomes for a single broadcast. */
    public List<DeliveryItem> deliveries(UUID broadcastId) {
        return jdbc.query("""
            SELECT d.delivery_id, d.user_id, COALESCE(u.full_name, 'Công dân') AS recipient_name,
                   COALESCE(d.phone_number, u.phone_number) AS phone_number, d.channel,
                   d.status::text AS status, d.error_message, d.sent_at
            FROM core_schema.alert_deliveries d
            LEFT JOIN core_schema.users u ON u.user_id = d.user_id
            WHERE d.broadcast_id = ?
            ORDER BY d.sent_at DESC
            """, (rs, i) -> {
                OffsetDateTime sent = rs.getObject("sent_at", OffsetDateTime.class);
                return new DeliveryItem(
                    rs.getObject("delivery_id", UUID.class),
                    rs.getObject("user_id", UUID.class),
                    rs.getString("recipient_name"),
                    rs.getString("phone_number"),
                    rs.getString("channel"),
                    rs.getString("status"),
                    rs.getString("error_message"),
                    sent == null ? null : sent.toInstant()
                );
            }, broadcastId);
    }
}
