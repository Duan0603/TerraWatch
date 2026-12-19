-- Story 4.48: a delivery row is also the task that sends it.
-- waiting = pending + next_attempt_at; being sent = pending + NULL, sent_at = start of the attempt; finished = sent / failed.

ALTER TABLE core_schema.alert_deliveries
    ADD COLUMN attempts SMALLINT NOT NULL DEFAULT 0,
    ADD COLUMN next_attempt_at TIMESTAMPTZ;

-- the SMS text the admin approved, so a resend does not change when the area is renamed
ALTER TABLE core_schema.alert_broadcasts
    ADD COLUMN sms_body TEXT;

CREATE INDEX idx_deliveries_pending ON core_schema.alert_deliveries (next_attempt_at) WHERE status = 'pending';
