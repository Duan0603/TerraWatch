package vn.terrawatch.core.repository;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import vn.terrawatch.core.dto.AlertBroadcastResponse;
import vn.terrawatch.core.dto.BroadcastHistoryItem;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;

@Repository
public class BroadcastRepository {
    public record Area(int id, String name) {}

    public record Recipient(UUID userId, String fcmToken) {}

    public record SmsRecipient(UUID userId, String phoneNumber) {}

    public record Stored(UUID broadcastId, Instant issuedAt) {}

    public record RunRef(UUID runId, String unitId, OffsetDateTime validUntil) {}

    /** Story 4.7: no FCM token here; a device token is a credential for pushing to that phone. */
    public record DeliveryItem(UUID deliveryId, UUID userId, String recipientName, String phoneNumber,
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
    public java.util.Optional<RunRef> citableRun(UUID runId) {
        return jdbc.query("""
            SELECT run_id, unit_id, valid_until FROM core_schema.forecast_runs
            WHERE run_id = ? AND review_status = 'approved' AND is_active AND availability = 'available' AND valid_until > now()
            """, (rs, i) -> new RunRef(rs.getObject("run_id", UUID.class), rs.getString("unit_id"),
                rs.getObject("valid_until", OffsetDateTime.class)), runId).stream().findFirst();
    }

    public Stored insert(UUID senderId, String title, String message, String severity, int areaId,
                         OffsetDateTime validUntil, int recipients, String idempotencyKey, RunRef run,
                         String incidentPhase) {
        return jdbc.queryForObject("""
            INSERT INTO core_schema.alert_broadcasts (sender_id, title, message, severity, target_channel, area_id, valid_until, total_recipients, idempotency_key, run_id, unit_id, incident_phase)
            VALUES (?, ?, ?, CAST(? AS core_schema.risk_level), 'all', ?, ?, ?, ?, ?, ?, ?)
            RETURNING broadcast_id, broadcast_time
            """, (rs, i) -> new Stored(rs.getObject("broadcast_id", UUID.class),
                rs.getObject("broadcast_time", OffsetDateTime.class).toInstant()),
            senderId, title, message, severity, areaId, validUntil, recipients, idempotencyKey,
            run == null ? null : run.runId(), run == null ? null : run.unitId(),
            incidentPhase);
    }

    public void insertDelivery(UUID broadcastId, Recipient to, boolean sent, String error) {
        jdbc.update("""
            INSERT INTO core_schema.alert_deliveries (broadcast_id, user_id, fcm_token, channel, status, error_message)
            VALUES (?, ?, ?, 'app_push', CAST(? AS core_schema.alert_delivery_status), ?)
            """, broadcastId, to.userId(), to.fcmToken(), sent ? "sent" : "failed", error);
    }

    /** Story 4.39: insert an SMS delivery row. */
    public void insertSmsDelivery(UUID broadcastId, SmsRecipient to, boolean sent, String error, String providerMessageId) {
        jdbc.update("""
            INSERT INTO core_schema.alert_deliveries (broadcast_id, user_id, phone_number, channel, status, error_message, provider_message_id)
            VALUES (?, ?, ?, 'sms', CAST(? AS core_schema.alert_delivery_status), ?, ?)
            """, broadcastId, to.userId(), to.phoneNumber(), sent ? "sent" : "failed", error, providerMessageId);
    }

    /** Single query to update both push and SMS delivery counts. */
    public void updateDeliveryCounts(UUID broadcastId, int pushSent, int pushFailed, int totalSms, int sentSms, int failedSms) {
        jdbc.update("""
            UPDATE core_schema.alert_broadcasts
            SET successful_deliveries = ?, failed_deliveries = ?,
                total_sms_recipients = ?, successful_sms = ?, failed_sms = ?
            WHERE broadcast_id = ?
            """, pushSent, pushFailed, totalSms, sentSms, failedSms, broadcastId);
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
                   COALESCE(d.phone_number, u.phone_number) AS phone_number,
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
                    rs.getString("status"),
                    rs.getString("error_message"),
                    sent == null ? null : sent.toInstant()
                );
            }, broadcastId);
    }
}
