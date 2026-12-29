-- Story 4.50: a token issued before the last password change or reset is refused (JwtAuthenticationFilter).
-- NULL = never changed, so every existing session stays valid.
ALTER TABLE core_schema.users ADD COLUMN password_changed_at TIMESTAMPTZ;
