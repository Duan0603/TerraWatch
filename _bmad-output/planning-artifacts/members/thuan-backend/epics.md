# Thuận — Backend Engineer / Architect

**Updated:** 2026-12-17 | **Scope:** services/core-api, gateway and docker-compose.yml

The project now predicts rainfall-triggered landslide hazard for the next **24 hours**. [Canonical epics and acceptance criteria](../../epics.md) and [PRD](../../prd.md) supersede the previous segmentation plan. This member file is an assignment view, not a second acceptance-criteria source.

## Owned / co-owned stories

- **Story 1.1:** Multi-role registration and JWT.
- **Story 1.2:** PostGIS forecast and observation schema.
- **Story 1.3:** Gateway routing and access.
- **Story 2.4:** Field reports and event inventory.
- **Story 4.1:** Persisted orchestration and resilience.
- **Story 4.4:** Admin SMS/FCM broadcast.
- **Story 4.39:** Multi-phase SMS alerts (eSMS/Twilio).
- **Stories 4.45–4.51:** Follow-ups from the 2026-12-17 review (below).

## Responsibilities

- Keep JWT/admin/officer/citizen scope; derive actor identity server-side.
- Add forecast runs/reviews beside observed incidents, not by reusing detection fields.
- Implement persisted jobs, bounded retries, idempotency and recovery; fix Redis environment mismatch.
- Support forecast review/expiry APIs (4.2), mobile sync/subscriptions (5.1/5.3) and integration (5.4).

## Input/output contract

GIS snapshots + AI predictions → persisted forecast/review APIs, published GeoJSON with validity, and admin-confirmed SMS/FCM delivery. Current notification mock must not be described as real delivery.

See [API specification](../../../../docs/API_SPECIFICATION.md) and [architecture](../../architecture.md). Forecast endpoints are planned, not currently deployed.

## Sequence and completion evidence

Data feasibility and contract agreement → implementation → integration → measured evidence. Re-estimate the previous five-week schedule after pilot data access. Keep backlog/ready-for-dev status until implementation and checks actually pass; documentation changes do not complete a story.

## Follow-up stories (review 2026-12-17)

Source: code and live-DB review of Stories 1.1, 1.2, 1.3, 2.4, 4.1, 4.4 and 4.39 against `main` at `6a3feab`. All are backlog; none has a story spec yet. Priority order: 4.45 → 4.46 → 4.47 → 4.49 → 4.48 → 4.50 → 4.51.

### Story 4.45: Honest SMS content and demo-data privacy

**Owner:** Thuận
**Sprint key:** 4-45-sms-honest-content-and-demo-phone
**Priority:** P0 — blocks closing 4.39

Residents receive a real landslide warning, never a disguised message, and no real person's phone is wired into shared demo data.

**Acceptance criteria:**
- Live eSMS sends the alert text itself; the "Xe … den nhan xe" carrier-template rewrite (`EsmsSender.toCarrierTemplate`) is never applied to a live send. The default brandname is empty (eSMS fixed-number free text); the test brandname is used only in sandbox.
- A new migration (V19, both migration folders) replaces the personal number set by V15 with a fictitious one; `database/seed.sql`, tests, `docs/test-cases/test-conditions.csv` and the 4.39 story file no longer contain it. A real test number comes only from `.env` or manual entry.
- The hotline always survives the 160-character limit: the area name is shortened, never the hotline; `SMS_HOTLINE` is honoured by every provider.
- Unit tests cover SMS body building, truncation, `normalizeE164`, `normalizeLocal` and the sandbox-only template path.
- Story 4.39 completion notes state what was actually delivered on 2026-11-11 (4 sends via carrier template, the rest rejected) instead of "live-tested with real SMS".

### Story 4.46: SMS that matches the admin's decision

**Owner:** Thuận, Huy
**Sprint key:** 4-46-broadcast-sms-matches-admin-intent

What the admin chooses and sees in the broadcast form is exactly what residents receive by SMS.

**Acceptance criteria:**
- The broadcast form sends `incidentPhase` (pre / during / post); the default is no longer a silent "during_incident" evacuation order.
- SMS wording depends on risk level and phase: a `low` or `medium` alert never says "SO TAN NGAY / CUC KY NGUY HIEM"; risk is written in Vietnamese, not `HIGH`.
- The admin either picks SMS as a channel or sees, before confirming, the exact SMS text that will go out; the 160-character counter applies to that text.
- The response status reflects SMS as well as push: an SMS-only broadcast where every SMS failed is not `DISPATCHED`.
- Preview shows `smsSubscribers`; the result screen shows SMS sent/failed.

### Story 4.47: Forecast jobs that run, retry and notify correctly

**Owner:** Thuận
**Sprint key:** 4-47-forecast-job-execution-correctness
**Priority:** Follow-up to 4.1; 4.1 AC1–AC3 are not met in practice

A newly created forecast job runs promptly, retries a bounded number of times and announces only committed results.

**Acceptance criteria:**
- A created job starts executing without waiting for the 5-minute recovery poller (nothing consumes `RAINFALL_INPUTS_UPDATED` today).
- The RUNNING status and `retry_count` are committed before the AI call; an exception that rolls back the result cannot reset the counter, so `max_retries` is always reached.
- `HAZARD_FORECAST_READY` and `RAINFALL_INPUTS_UPDATED` are published only after the transaction commits.
- The AI HTTP call does not hold a database transaction open.
- Stuck-job detection uses the time a job started, not when it was created.
- Two concurrent creates with the same idempotency key return the same run, never a 500.
- An integration test on the real test database covers rollback-then-retry and publish-after-commit (the current tests mock the repository and cannot see transaction bugs).

### Story 4.48: Asynchronous delivery and resend of failed alerts

**Owner:** Thuận
**Sprint key:** 4-48-broadcast-async-delivery-and-resend
**Priority:** Completes 4.4 AC "bounded retries" and the 30s Push / 60s SMS target

A broadcast to hundreds of residents neither times out at the gateway nor silently loses failed messages.

**Acceptance criteria:**
- `POST /notifications/broadcast` stores the broadcast and its delivery tasks, then returns; push and SMS sending happens off the request thread.
- Failed deliveries with a retryable error are resent by a scheduled job with a bounded attempt count and backoff; permanent errors (unregistered token, invalid number) are not retried.
- Deliveries and counts stay correct if the service restarts mid-broadcast (pending tasks resume, nothing is sent twice).
- Revoking a broadcast stops pending resends.
- Measured submission time for a documented recipient count is recorded in the story completion notes (4.4 AC11 was never measured).

### Story 4.49: Exact broadcast targeting

**Owner:** Thuận
**Sprint key:** 4-49-broadcast-exact-area-targeting

An emergency alert reaches exactly the area the admin selected.

**Acceptance criteria:**
- A broadcast requires `areaId` (or an approved `runId` that resolves to one area); the substring match on `targetArea` (`name.contains(target) || target.contains(name)`) is removed.
- An unknown or inactive area returns 400/404; nothing is sent.
- What is stored (`area_id`) is exactly the area recipients were selected from.

### Story 4.50: Deny-by-default security and session revocation

**Owner:** Thuận
**Sprint key:** 4-50-deny-by-default-and-session-revocation

A new endpoint is private unless declared public, and a changed password or stolen token stops working.

**Acceptance criteria:**
- The blanket `/api/v1/**` `permitAll` is replaced by an explicit public list (auth entry points, docs, public map reads); everything else requires authentication. Existing web and mobile flows keep working (verified by the e2e suite).
- CORS allows only origins configured via environment, not `*` with credentials.
- Changing or resetting a password invalidates tokens issued before it (e.g. `password_changed_at` compared with the token's `iat`).
- Login and password-reset endpoints have a stricter rate limit than the general API.

### Story 4.51: Gateway and migration hygiene

**Owner:** Thuận
**Sprint key:** 4-51-gateway-and-migration-hygiene

Small infrastructure gaps found in review are closed.

**Acceptance criteria:**
- `database/migrations/` matches `services/core-api/.../db/migration/` (V15 is missing there today; V3 differs by one comment); the two `@Disabled` cases in `MigrationDirectoriesInSyncTest` are enabled and the known-difference exceptions removed.
- The gateway sets `client_max_body_size` large enough for a 700 KB photo in base64 JSON; preflight `OPTIONS` is rate-limited.
- Broadcasts past `valid_until` read as expired wherever status is counted (history, KPI), not `active`.
- The README notes how to run the stack when a local PostgreSQL already holds port 5432 (override file mapping 5433).

### Story 4.52: SMS sandbox by default and forecast job cleanup

**Owner:** Thuận
**Sprint key:** 4-52-sms-sandbox-default-and-forecast-job-cleanup

Deferred items from the reviews of 4.45 and 4.47 are closed.

**Acceptance criteria:**
- With `ESMS_SANDBOX` unset, core-api runs eSMS in sandbox mode, in Docker and as a plain jar; `ESMS_SANDBOX=0` still sends live SMS.
- `ForecastJobService` has no dead try/catch around `events.publishEvent`, which never throws.
- A job that ends `UNAVAILABLE` is logged as `UNAVAILABLE`, not `COMPLETED`.

### Review stories to close

Run code review and move to done once their follow-ups above are merged: 2.4 (ready now), 4.4, 4.39 (after 4.45), 4.15, 4.23.
