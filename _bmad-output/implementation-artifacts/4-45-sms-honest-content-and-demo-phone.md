# Story 4.45: Honest SMS content and demo-data privacy

Status: ready-for-dev

**Owner:** Thuận · **Priority:** P0, blocks closing Story 4.39 · **Branch:** `fix/thuan/sms-real-content-and-demo-phone`

## Story

As a resident subscribed to SMS alerts,
I want the SMS I receive to be the actual landslide warning with a working hotline,
so that I understand the danger and know whom to call. No real person's phone number should be wired into shared demo data.

## Acceptance Criteria

1. **AC1 — No disguised SMS:** a live eSMS send carries the alert text itself. The "Xe … den nhan xe" carrier-template rewrite (`EsmsSender.toCarrierTemplate`) never reaches a live send. The default eSMS brandname is empty, everywhere a default is declared (eSMS fixed number, `SmsType 8`, free text). The test brandname `Baotrixemay` is documented as sandbox-only.
2. **AC2 — No personal phone in shared data:** a new migration `V19` (byte-identical in both migration folders) sets the demo citizen `33333333-3333-3333-3333-333333333333` to a fictitious number. `database/seed.sql`, `SmsBroadcastApiTest`, `docs/test-cases/test-conditions.csv` and the 4.39 story file no longer contain `0854346968` in any form. `V15` is the only exception: an applied Flyway migration cannot be edited without a checksum failure. A real test number comes only from `.env` or manual entry.
3. **AC3 — Hotline always survives:** when an SMS body would exceed 160 characters, the area name is shortened, never the hotline. `SMS_HOTLINE` reaches the recipient unchanged with every provider (eSMS, Twilio, SMS Gateway).
4. **AC4 — Tests:** unit tests cover SMS body building, the 160-character fit keeping the hotline, `normalizeE164`, `normalizeLocal`, and the fact that no provider rewrites the body (any brandname, sandbox or live).
5. **AC5 — Honest record for 4.39:** the 4.39 completion notes state what actually happened on 2026-11-11, instead of "live-tested with real SMS delivery":
   - 1 Twilio trial send rejected ("Invalid template name").
   - 2 eSMS sends rejected (146 "Sai template Brandname CSKH").
   - 4 eSMS sends accepted only after the text was rewritten into the "nhan xe" carrier template.
   - 1 eSMS send rejected (103 "Balance not enough").

## Tasks / Subtasks

- [ ] **T1 — Delete the carrier template (AC1)**
  - [ ] `EsmsSender.send`: send `body` unchanged. Delete `toCarrierTemplate`, `PATTERN_AREA`, `PATTERN_RISK`, the stale Javadoc above `fixedNumber`, and the now-unused `Pattern`/`Matcher` imports.
  - [ ] Empty default brandname in all three places: `SmsConfig` (`${esms.brandname:}`), `application.yml` (`${ESMS_BRANDNAME:}`), `docker-compose.yml:63` (`${ESMS_BRANDNAME-${SMS_BRANDNAME:-}}`; keep `-`, not `:-`, so a value that is set but empty still means fixed number).
  - [ ] `.env.example:42`: rewrite the comment so `Baotrixemay` is described as sandbox-only. Live sends with it are rejected by carriers (error 146).
- [ ] **T2 — Fit the area, keep the hotline (AC3)**
  - [ ] `TwilioSmsSender.smsBody`: build the text; if it is longer than 160, shorten `area` by the overflow and rebuild. Keep the existing `Math`/`String` style; no new class.
  - [ ] Keep a final hard cap at 160 only as a guard for an absurd hotline (`shortcut:` comment).
- [ ] **T3 — V19 migration (AC2)**
  - [ ] Add `V19__anonymize_demo_citizen_phone.sql` to `services/core-api/src/main/resources/db/migration/` **and** `database/migrations/` (identical bytes, LF):
    `UPDATE core_schema.users SET phone_number = '0900000000' WHERE user_id = '33333333-3333-3333-3333-333333333333';`
  - [ ] Do not add a `WHERE phone_number = '<old>'` clause, because it would put the personal number back into the repo.
- [ ] **T4 — Scrub the number (AC2)**: replace it with `0900000000` (or `+84900000000` where the text shows E.164) in:
  - [ ] `database/seed.sql:14`
  - [ ] `services/core-api/src/test/java/vn/terrawatch/core/controller/SmsBroadcastApiTest.java:91`
  - [ ] `docs/test-cases/test-conditions.csv:2957` (AC-BRD-011 quotes 4.39 AC8)
  - [ ] `_bmad-output/implementation-artifacts/4-39-core-multi-phase-sms-alert-system.md` lines 20, 28, 83, 96, 143, 218, 221
  - [ ] Verify: `git grep -nE "0?854346968"` lists only `V15__multi_phase_sms_broadcast.sql`.
- [ ] **T5 — Tests (AC4)**
  - [ ] `EsmsSenderTest`: replace `liveBaotrixemayBrandnameRewritesTheBodyIntoTheCarrierTemplate` with one test asserting `Content == body` for `{"Baotrixemay", "RealBrand", ""}` × `{sandbox, live}`. Delete the `toCarrierTemplate` assertions (around lines 200-212).
  - [ ] `TwilioSmsSenderTest.templatesAreAsciiAtMost160CharsAndPerPhase`: the long-area case currently asserts `endsWith("...")`. Change it to: length ≤ 160 **and** ends with the hotline for every phase. Add one case with a long hotline such as `"1900 1234 5678"`.
  - [ ] `normalizeE164` (`TwilioSmsSenderTest.e164Normalisation`) and `normalizeLocal` (`EsmsSenderTest`) are already covered. Do not duplicate them; only extend them if T2 changes their callers.
- [ ] **T6 — 4.39 record (AC5)**: rewrite completion notes lines 218 and 221 with the delivery table above. Remove the "CSKH brandname `Baotrixemay`" claim on line 220, or mark it as test-only.
- [ ] **T7 — Verify**: `mvn -B test` (the whole core-api suite, including `MigrationDirectoriesInSyncTest`, `BroadcastBoundaryApiTest`, `SmsGateSenderTest`). Start core-api against the local DB and confirm Flyway applies V19 and nothing else.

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

### Debug Log References

### Completion Notes List

- Story context created 2026-12-17 from a code review of `main` @ `6a3feab` and the local DB.

### File List
