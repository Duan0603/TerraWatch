---
baseline_commit: d94310c
---

# Story 4.45: Honest SMS content and demo-data privacy

Status: done

**Owner:** Thuận · **Priority:** P0, blocks closing Story 4.39 · **Branch:** `fix/thuan/sms-real-content-and-demo-phone`

## Story

As a resident subscribed to SMS alerts,
I want the SMS I receive to be the actual landslide warning with a working hotline,
so that I understand the danger and know whom to call. No real person's phone number should be wired into shared demo data.

## Acceptance Criteria

1. **AC1 — No disguised SMS:** a live eSMS send carries the alert text itself. The "Xe … den nhan xe" carrier-template rewrite (`EsmsSender.toCarrierTemplate`) never reaches a live send. The default eSMS brandname is empty, everywhere a default is declared (eSMS fixed number, `SmsType 8`, free text). The test brandname `Baotrixemay` is documented as sandbox-only.
2. **AC2 — No personal phone in shared data:** a new migration `V19` (byte-identical in both migration folders) sets the demo citizen `33333333-3333-3333-3333-333333333333` to no phone (`NULL`), because any dialable number could belong to a stranger (review decision 2026-12-17). `database/seed.sql`, `SmsBroadcastApiTest`, `docs/test-cases/test-conditions.csv` and the 4.39 story file no longer contain the personal number set by `V15` (line 18), in any form. `V15` is the only exception: an applied Flyway migration cannot be edited without a checksum failure. A real test number comes only from `.env` or manual entry.
3. **AC3 — Hotline always survives:** when an SMS body would exceed 160 characters, the area name is shortened, never the hotline. `SMS_HOTLINE` reaches the recipient unchanged with every provider (eSMS, Twilio, SMS Gateway).
4. **AC4 — Tests:** unit tests cover SMS body building, the 160-character fit keeping the hotline, `normalizeE164`, `normalizeLocal`, and the fact that no provider rewrites the body (any brandname, sandbox or live).
5. **AC5 — Honest record for 4.39:** the 4.39 completion notes state what actually happened on 2026-11-11, instead of "live-tested with real SMS delivery":
   - 1 Twilio trial send rejected ("Invalid template name").
   - 2 eSMS sends rejected (146 "Sai template Brandname CSKH").
   - 4 eSMS sends accepted only after the text was rewritten into the "nhan xe" carrier template.
   - 1 eSMS send rejected (103 "Balance not enough").

## Tasks / Subtasks

- [x] **T1 — Delete the carrier template (AC1)**
  - [x] `EsmsSender.send`: send `body` unchanged. Delete `toCarrierTemplate`, `PATTERN_AREA`, `PATTERN_RISK`, the stale Javadoc above `fixedNumber`, and the now-unused `Pattern`/`Matcher` imports.
  - [x] Empty default brandname in all three places: `SmsConfig` (`${esms.brandname:}`), `application.yml` (`${ESMS_BRANDNAME:}`), `docker-compose.yml:63` (`${ESMS_BRANDNAME-${SMS_BRANDNAME:-}}`; keep `-`, not `:-`, so a value that is set but empty still means fixed number).
  - [x] `.env.example:42`: rewrite the comment so `Baotrixemay` is described as sandbox-only. Live sends with it are rejected by carriers (error 146).
- [x] **T2 — Fit the area, keep the hotline (AC3)**
  - [x] `TwilioSmsSender.smsBody`: build the text; if it is longer than 160, shorten `area` by the overflow and rebuild. Keep the existing `Math`/`String` style; no new class.
  - [x] Keep a final hard cap at 160 only as a guard for an absurd hotline (`shortcut:` comment).
- [x] **T3 — V19 migration (AC2)**
  - [x] Add `V19__anonymize_demo_citizen_phone.sql` to `services/core-api/src/main/resources/db/migration/` **and** `database/migrations/` (identical bytes, LF):
    `UPDATE core_schema.users SET phone_number = NULL WHERE user_id = '33333333-3333-3333-3333-333333333333';`
  - [x] Do not add a `WHERE phone_number = '<old>'` clause, because it would put the personal number back into the repo.
- [x] **T4 — Scrub the number (AC2)**: replace it with `0900000000` (seed: `NULL`) (or `+84900000000` where the text shows E.164) in:
  - [x] `database/seed.sql:14`
  - [x] `services/core-api/src/test/java/vn/terrawatch/core/controller/SmsBroadcastApiTest.java:91`
  - [x] `docs/test-cases/test-conditions.csv:2957` (AC-BRD-011 quotes 4.39 AC8)
  - [x] `_bmad-output/implementation-artifacts/4-39-core-multi-phase-sms-alert-system.md` lines 20, 28, 83, 96, 143, 218, 221
  - [x] Verify: a repo-wide search for the number in `V15` line 18 lists only `V15__multi_phase_sms_broadcast.sql`.
- [x] **T5 — Tests (AC4)**
  - [x] `EsmsSenderTest`: replace `liveBaotrixemayBrandnameRewritesTheBodyIntoTheCarrierTemplate` with one test asserting `Content == body` for `{"Baotrixemay", "RealBrand", ""}` × `{sandbox, live}`. Delete the `toCarrierTemplate` assertions (around lines 200-212).
  - [x] `TwilioSmsSenderTest.templatesAreAsciiAtMost160CharsAndPerPhase`: the long-area case currently asserts `endsWith("...")`. Change it to: length ≤ 160 **and** ends with the hotline for every phase. Add one case with a long hotline such as `"1900 1234 5678"`.
  - [x] `normalizeE164` (`TwilioSmsSenderTest.e164Normalisation`) and `normalizeLocal` (`EsmsSenderTest`) are already covered. Do not duplicate them; only extend them if T2 changes their callers.
- [x] **T6 — 4.39 record (AC5)**: rewrite completion notes lines 218 and 221 with the delivery table above. Remove the "CSKH brandname `Baotrixemay`" claim on line 220, or mark it as test-only.
- [x] **T7 — Verify**: `mvn -B test` (the whole core-api suite, including `MigrationDirectoriesInSyncTest`, `BroadcastBoundaryApiTest`, `SmsGateSenderTest`). Start core-api against the local DB and confirm Flyway applies V19 and nothing else.

### Review Findings

Code review 2026-12-17 (Blind Hunter, Edge Case Hunter, Acceptance Auditor and Ponytail layers, run inline), range `d94310c..6b65ef9`.

- [x] [Review][Decision] Demo citizen's fictitious number may reach a real stranger — `0900000000` is a dialable Mobifone-format number, `database/seed.sql:138` subscribes the demo citizen to area 1 with `channel_sms = TRUE`, and `application.yml:107` defaults `ESMS_SANDBOX` to `0`. With eSMS credentials in live mode, any broadcast to area 1 now texts this number (charged) instead of the developer's own phone. Options: set the demo phone to NULL; keep the number but turn the demo SMS subscription off; or make sandbox the safe default. **Resolved: option 1, demo phone set to NULL in V19 and seed.**
- [x] [Review][Patch] Long-area test does not pin the length, so over-shortening would pass [services/core-api/src/test/java/vn/terrawatch/core/client/TwilioSmsSenderTest.java:175]
- [x] [Review][Patch] Ponytail: unused `log` field and its two slf4j imports in `EsmsSender` (3 lines to delete) [services/core-api/src/main/java/vn/terrawatch/core/client/EsmsSender.java:21]
- [x] [Review][Defer] `smsBody`, `stripDiacritics` and `normalizeE164` live in `TwilioSmsSender` but serve every provider [services/core-api/src/main/java/vn/terrawatch/core/client/TwilioSmsSender.java:94] — deferred, pre-existing; move with Story 4.46's wording rework
- [x] [Review][Defer] `riskLevel.toUpperCase()` without `Locale.ROOT` [services/core-api/src/main/java/vn/terrawatch/core/client/TwilioSmsSender.java:96] — deferred, pre-existing; 4.46 rewrites risk wording
- [x] [Review][Defer] `ESMS_SANDBOX` defaults differ: `application.yml` `0` (live) vs `docker-compose.yml` `1` [services/core-api/src/main/resources/application.yml:107] — deferred, pre-existing (part of the decision above if that option is chosen)
- [x] [Review][Defer] The personal number remains in `V15` and in git history [services/core-api/src/main/resources/db/migration/V15__multi_phase_sms_broadcast.sql:18] — deferred, pre-existing; removing it needs a history rewrite, a team decision

## Dev Notes

### Current state of the files touched (read 2026-12-17 on `main` @ `6a3feab`)

| File | Today | This story changes | Must preserve |
|---|---|---|---|
| `client/EsmsSender.java` | Live and `Baotrixemay` rewrites the body into the "Xe … nhan xe" template, with hotline hard-coded to 112. `fixedNumber(brandname)` chooses `SmsType 8` (no brandname) or `2`. | Remove the rewrite and its helpers. | `request(...)` map shape, `SmsType 8/2` logic, `normalizeLocal`, all error mapping (`CodeResult`, timeouts, interrupt flag). Do not touch the tests covering these. |
| `client/TwilioSmsSender.java` | `smsBody` cuts at 157 + `"..."`, so a long area name removes the hotline at the end. Also hosts `normalizeE164` (used by `SmsGateSender`) and `stripDiacritics`. | `smsBody` fitting only. | Template wording (Story 4.46 changes it, not this story), ASCII/GSM-7 output, `normalizeE164` behaviour. |
| `config/SmsConfig.java` | `@Value("${esms.brandname:Baotrixemay}")` | Default becomes empty. | Provider order: smsgate → esms → twilio → failing lambda. The positional call in `TwilioSmsSenderTest:138` keeps compiling because the signature is unchanged. |
| `application.yml:106`, `docker-compose.yml:63` | Default `Baotrixemay` | Default empty. | Other `esms.*` keys. |
| `service/NotificationService.java:129` | Calls `TwilioSmsSender.smsBody(phase, area.name(), level, hotline)` | Nothing. | — |
| `service/PhoneOtpService.java:61` | Sends the OTP text through the same `SmsSender`. | Nothing. Side effect: OTP via `Baotrixemay` live was also rewritten into "nhan xe" and was useless; now it goes out verbatim. | — |

### Ponytail decisions
- **Delete, don't gate.** The AC says "never applied to a live send". In sandbox eSMS delivers nothing, so a sandbox-only rewrite would have no purpose. Deleting `toCarrierTemplate` (~45 lines plus 1 test) is the smallest complete change. Live `Baotrixemay` now fails honestly with eSMS 146, which is the truth about that brandname.
- No new class, interface or config key. The SMS text stays in `TwilioSmsSender.smsBody`. Moving it is Story 4.46's call when it reworks the wording.
- `SMS_HOTLINE` "honoured by every provider" holds once providers stop rewriting bodies. No per-provider code is needed.

### Architecture / boundaries
- Core API only (`services/core-api`) plus the shared `database/` copies and docs. No GIS/AI change.
- Schema change is data-only (`UPDATE`) in `core_schema`. Flyway owns migrations, and both folders must stay identical (`MigrationDirectoriesInSyncTest`, which already tolerates only V15 and V3; V19 must not join that list).
- Latest migration on `main` is V18 (`phone_otp_codes`), so this one is **V19**.

### Testing
- JUnit 5 + AssertJ. HTTP is faked with the existing `FakeHttpClient.inject` helper (see `EsmsSenderTest`). No real provider calls.
- DB tests need Postgres: locally `AUTH_TEST_DATABASE_URL=jdbc:postgresql://localhost:5433/auth_story_1_1_test` (this machine maps the PostGIS container to 5433). CI already runs `mvn -B clean verify` with a Postgres service.

### Previous story intelligence
- **4.39** (same author): the delivery evidence is in `core_schema.alert_deliveries` on the local DB (8 rows, 2026-11-10/11). AC5 is based on those rows.
- **4.42 / 4.44** (Lâm) added `SmsGateSender` (Android phone SIM, sends the text untouched) and phone OTP over the same `SmsSender`. Both rely on the body not being rewritten, so this story makes them consistent.
- Recent hardening commits `7b7573a`, `5f1b9ca` (Quân) fixed eSMS/Twilio error mapping and added many sender tests. Keep them green and do not rewrite them.

### Out of scope (later stories)
- Wording by risk level and phase, Vietnamese risk names, admin-chosen SMS text → **4.46**.
- `alert_deliveries.phone_number` rows already holding the old number in local databases are audit history and are not rewritten here. Clean the local DB manually if needed.
- Copying V15 into `database/migrations/` → **4.51**.

### References
- [Source: _bmad-output/planning-artifacts/members/thuan-backend/epics.md#Story 4.45]
- [Source: _bmad-output/planning-artifacts/prd.md#L69 — 160-character application limit]
- [Source: services/core-api/src/test/java/vn/terrawatch/core/migration/MigrationDirectoriesInSyncTest.java]
- [Source: local DB `core_schema.alert_deliveries`, queried 2026-12-17]

## Dev Agent Record

### Agent Model Used

Claude Opus 5.5 (Claude Code); the T4 number scrub was delegated to Antigravity CLI (`agy`) with write access limited to the 4 listed files and no shell commands, then verified by hand.

### Debug Log References

- RED: `EsmsSenderTest.theAlertTextIsNeverRewrittenWhateverTheBrandnameOrMode` failed with the "Xe … den nhan xe" body; `TwilioSmsSenderTest.templatesAreAsciiAtMost160CharsAndPerPhase` failed because the hotline was cut. Both are GREEN after T1/T2.
- Full suite (Maven in Docker, test DB `auth_story_1_1_test`): 2001 tests, 0 failures. 3 errors were environmental: `MigrationDirectoriesInSyncTest` could not see `../../database` because only `core-api` was mounted, and `AuthorizationMatrixTest` hit "too many clients" in Postgres. Rerun with the whole repo mounted: both pass (266 + 4 tests, the 2 pre-existing `@Disabled` cases skipped).
- Local DB: `docker compose up -d --build core-api` applied V16–V19. After the review patch, V19 sets the demo citizen phone to NULL (local V19 history row re-run, see Change Log).

### Completion Notes List

- Story context created 2026-12-17 from a code review of `main` @ `6a3feab` and the local DB.
- AC1: `EsmsSender` sends the body as written. `toCarrierTemplate`, its regexes and its imports are deleted (≈45 lines). The default brandname is empty in `SmsConfig`, `application.yml` and `docker-compose.yml`; `.env.example` marks `Baotrixemay` as sandbox-only.
- AC2: `V19__anonymize_demo_citizen_phone.sql` is identical in both migration folders. The number is gone from the repo except in `V15` (immutable) and git history.
- AC3: `smsBody` shortens the area by the overflow and rebuilds the text. A hard 160 cap remains only for an absurd hotline (`shortcut:` comment).
- AC4: one matrix test (4 brandnames × sandbox/live) replaces the two rewrite tests and the template-edge test. The long-area case now checks every phase × 2 hotlines. `normalizeE164` and `normalizeLocal` were already covered and are unchanged.
- AC5: the 4.39 completion notes now show the real delivery table from `alert_deliveries`.

### File List

- `services/core-api/src/main/java/vn/terrawatch/core/client/EsmsSender.java` (modified)
- `services/core-api/src/main/java/vn/terrawatch/core/client/TwilioSmsSender.java` (modified)
- `services/core-api/src/main/java/vn/terrawatch/core/config/SmsConfig.java` (modified)
- `services/core-api/src/main/resources/application.yml` (modified)
- `services/core-api/src/main/resources/db/migration/V19__anonymize_demo_citizen_phone.sql` (new)
- `database/migrations/V19__anonymize_demo_citizen_phone.sql` (new)
- `database/seed.sql` (modified)
- `docker-compose.yml` (modified)
- `.env.example` (modified)
- `services/core-api/src/test/java/vn/terrawatch/core/client/EsmsSenderTest.java` (modified)
- `services/core-api/src/test/java/vn/terrawatch/core/client/TwilioSmsSenderTest.java` (modified)
- `services/core-api/src/test/java/vn/terrawatch/core/controller/SmsBroadcastApiTest.java` (modified)
- `docs/test-cases/test-conditions.csv` (modified)
- `_bmad-output/implementation-artifacts/4-39-core-multi-phase-sms-alert-system.md` (modified)
- `_bmad-output/implementation-artifacts/4-45-sms-honest-content-and-demo-phone.md` (modified)
- `_bmad-output/implementation-artifacts/sprint-status.yaml` (modified)

### Change Log

- 2026-12-17: Implemented AC1–AC5; status → review.
- 2026-12-17: AC2 text and the T4 verify step no longer quote the personal number. This is an exception to the dev-story rule of not editing ACs, because the spec itself must not leak what the story removes.
- 2026-12-17: Code review. 1 decision, 2 patches, 4 deferred, 3 dismissed. Decision resolved as option 1: V19 and `seed.sql` set the demo citizen phone to `NULL`, not a dialable fictitious number (AC2 reworded accordingly). V19 was edited in place because it had not been pushed. The local DB's v19 row in `flyway_schema_history` was deleted so Flyway re-runs it. Patches: long-area test pins length 160; unused `log` removed from `EsmsSender`.
