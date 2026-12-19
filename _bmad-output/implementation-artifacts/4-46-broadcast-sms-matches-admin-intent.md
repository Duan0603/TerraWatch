# Story 4.46: SMS that matches the admin's decision

Status: ready-for-dev

<!-- Source: planning-artifacts/members/thuan-backend/epics.md#Story 4.46. AC1-5 come from the epic. AC6-11 were added by the owner on 2026-12-19 from the reviews of 4.4 and 4.39. Owners: Thuận (core-api), Huy (apps/webgis, please review the web part). -->

## Story

As an administrator sending an emergency alert,
I want residents to receive by SMS exactly what I chose and saw in the broadcast form, and to be told truthfully what was sent,
so that a low-risk notice is never turned into an evacuation order and no alert is sent twice by mistake.

## Acceptance Criteria

1. **Phase is chosen, never assumed.** The form has a required choice of phase (`pre_incident`, `during_incident`, `post_incident`) with nothing preselected, and sends it as `incidentPhase`. `POST /notifications/broadcast` without a phase, or with a blank one, returns 400 and stores and sends nothing.
2. **Wording follows risk and phase.** The SMS follows the table in Dev Notes. `low` and `medium` never contain "SO TAN NGAY" or "CUC KY NGUY HIEM" in any phase. Risk is written THAP / TRUNG BINH / CAO / RAT CAO, never `HIGH`. The form has a required risk level, filled in from the cited forecast when there is one, otherwise chosen by the admin.
3. **The admin sees the exact SMS.** Before typing "XAC NHAN", the admin sees the full SMS text, built by the server with the same function that sends it, and a `n/160` counter on that text. The order cannot be confirmed until that text has loaded for the current area, risk and phase.
4. **Status covers SMS.** The response `status` counts push and SMS together: nothing accepted out of at least one attempt is `FAILED`, some is `PARTIAL`, all is `DISPATCHED`. An SMS-only broadcast where every SMS failed is `FAILED`. A broadcast that only reaches the web/app inbox stays `DISPATCHED`.
5. **Counts are visible.** The preview shows `smsSubscribers`; the result screen shows SMS sent and failed. (Already in the code since 4.42; verify and cover with a test.)
6. **A lost answer is not "nothing was sent".** When the server does not answer, or answers 5xx, the form says the result is unknown and to check "Lịch sử lệnh" before sending again. Sending the same order again, also after closing and reopening the form, reuses the same `eventId`, so the server answers 409 instead of alerting twice. A different order gets a new `eventId`.
7. **History counts SMS.** `GET /notifications/broadcasts` returns the SMS recipients, sent and failed counts. The history screen uses them for the status and the channels: an SMS-only broadcast where every SMS failed shows "GỬI THẤT BẠI", not "ĐÃ GỬI".
8. **"Sent", not "received".** The history list and the KPI strip say "đã gửi" where the number only means the provider accepted the message.
9. **A sandbox SMS is not a sent SMS.** With the eSMS sandbox on, an accepted message is recorded as failed with the reason "eSMS chế độ thử (sandbox): không gửi tin thật".
10. **Real sending is opt-in.** Without `ESMS_SANDBOX`, or with an empty or unknown value, core-api uses the sandbox. Only `0` or `false` sends real, paid SMS.
11. **Documents match the code.** Story 4.4 AC3, AC5 and AC8 and `docs/API_SPECIFICATION.md` describe what exists.

## Tasks / Subtasks

- [ ] **Task 1: SMS wording (AC 2)**
  - [ ] `TwilioSmsSender.template`: implement the table below. Keep `smsBody(phase, areaName, riskLevel, hotline)`, the ASCII conversion and the area shortening as they are.
  - [ ] `TwilioSmsSenderTest`: all 4 levels × 3 phases: at most 160 characters with a 300-character area, ASCII only, hotline present, Vietnamese risk words, no evacuation wording for `low`/`medium`.
- [ ] **Task 2: Phase required, status, preview text (AC 1, 3, 4)**
  - [ ] `NotificationService.broadcastAlert`: drop the default on line 59; null or blank gives the existing 400 "Invalid incidentPhase". Drop the second default in `BroadcastRepository.insert`.
  - [ ] Same method: compute `status` from push + SMS.
  - [ ] `GET /broadcast/preview`: optional `riskLevel` and `incidentPhase`. With both, the answer has `smsText`; with neither, `smsText` is null and nothing else changes. An invalid value, or only one of the two, returns 400.
  - [ ] Update the tests that post without a phase (list in Dev Notes) and turn the "null defaults to during_incident" rows of `StaffValidationMatrixTest` into 400 rows.
  - [ ] One API test: `smsText` from the preview equals `payload.sms_body` of the broadcast sent with the same values.
- [ ] **Task 3: SMS counts in history (AC 7)**
  - [ ] Add `smsRecipients`, `smsSent`, `smsFailed` to `BroadcastHistoryItem` and to the `history()` SELECT (columns exist since V15; read NULL as 0).
- [ ] **Task 4: eSMS sandbox (AC 9, 10)**
  - [ ] `EsmsSender.doSend`: code 100 with `sandbox` on returns `Result.failed(...)` with the text of AC9.
  - [ ] `application.yml` and the `@Value` in `SmsConfig`: default `1`; sandbox is on unless the value is `0` or `false`.
  - [ ] Tests for both: the result in sandbox and live mode, and the values missing, empty, `1`, `0`, `false`, `yes`.
- [ ] **Task 5: Broadcast form (AC 1, 2, 3, 5)**
  - [ ] `BroadcastModal.jsx`: two native `<select>` with labels, "Giai đoạn" and "Mức nguy cơ". Both are required before "Tiếp tục". Choosing a basis fills in the risk.
  - [ ] Send `incidentPhase` and the chosen risk. Remove the `urgency` rule that turns every non-extreme level into `HIGH`.
  - [ ] `getPreview(areaId, riskLevel, incidentPhase)`; call it again when any of the three changes. Show `smsText` with `n/160` in step 1 and step 2. Label the message box as the app notification, so the two texts are not confused.
  - [ ] Result screen: the heading follows `status`, so a `PARTIAL` or `FAILED` order has no green "ĐÃ GỬI". Step 3 text names SMS as well as Firebase. The total-failure error names SMS, not "0 thiết bị".
- [ ] **Task 6: Unknown result and double sending (AC 6)**
  - [ ] `broadcastApi.sendBroadcast`: no `err.response`, or status >= 500, gives the "unknown result" error.
  - [ ] Keep the id outside the component, together with the order it belongs to (see Dev Notes).
- [ ] **Task 7: History and KPI (AC 7, 8)**
  - [ ] `broadcastHistory.js`: `deliveryStatus` and `channels` use push + SMS. `BroadcastHistoryModal.jsx:332` and `kpis.js:38`: "đã gửi", with SMS included.
- [ ] **Task 8: Web tests (AC 1-8)**
  - [ ] Node: `test-broadcast-history.mjs` (SMS-only failed, mixed partial), `test-aoi-csv-kpi.mjs` (wording), and `broadcastReach` / `sendResultText` with SMS.
  - [ ] Playwright with mocked API: phase and risk are required; the exact SMS is shown; the posted body has the phase and risk; a lost answer followed by close, reopen and resend posts the same `eventId`; a changed order posts a new one.
- [ ] **Task 9: Documents (AC 11)**
  - [ ] `docs/API_SPECIFICATION.md` broadcast, preview and history rows (line 17 still says SMS is not sent).
  - [ ] Story 4.4: correct AC3, AC5 and AC8 with a dated note; do not rewrite the rest.

## Dev Notes

### SMS wording

`{R}` is THAP, TRUNG BINH, CAO or RAT CAO (from `low`, `medium`, `high`, `extreme`). `{A}` is the area, `{H}` the hotline.

| Phase | low, medium | high, extreme |
|---|---|---|
| pre_incident | `[TERRAWATCH-CANH BAO SOM] Nguy co sat lo muc {R} tai {A} trong 24h toi. Theo doi va chuan bi san. Hotline: {H}` | `[TERRAWATCH-CANH BAO SOM] Nguy co sat lo muc {R} tai {A} trong 24h toi. Chu dong so tan. Hotline: {H}` |
| during_incident | `[TERRAWATCH-CANH BAO] Nguy co sat lo muc {R} tai {A}. Tranh suon doc, khe suoi, nghe chi dan dia phuong. Cuu ho: {H}` | `[TERRAWATCH-KHAN CAP] SO TAN NGAY! Nguy co sat lo muc {R} tai {A}. Di chuyen den noi cao/diem tap trung. Cuu ho: {H}!` |
| post_incident | `[TERRAWATCH-THONG BAO] Giai doan khan cap tai {A} da qua. Van tranh suon doc, duong sat lo. Ho tro: {H}` | same as low, medium |

- "CUC KY NGUY HIEM" is gone from every cell: the risk word now carries the level.
- The old post-incident text said "da ha muc AN TOAN". It is replaced because the system has no data that proves an area is safe, and the PRD forbids implying an all-clear.
- The fixed part of every cell leaves at least 40 characters for the area name with hotline 112; longer names are shortened by `smsBody` as today. The test in Task 1 is the check.

### Current behaviour (read before editing)

- `NotificationService.java:59` turns a missing phase into `during_incident`, and `BroadcastRepository.insert` does it again. The web form sends no phase, so **every** web broadcast today sends "SO TAN NGAY ... CUC KY NGUY HIEM", at any risk level.
- `BroadcastModal.jsx` sends `urgency: activeEvent?.risk === 'extreme' ? 'EXTREME' : 'HIGH'`, so a `low` or `medium` forecast is stored and sent as high. `activeEvent` can also be a forecast that is not approved; the prefilled risk must come from `basis` only.
- `pushStatus` ignores SMS. Keep the early `NO_RECIPIENTS` return and the inbox-only `DISPATCHED` case (`BroadcastBoundaryApiTest:162`).
- `broadcastApi.sendBroadcast` throws on `FAILED` only when no SMS went out and nobody follows the area in the app. Keep that rule, and keep `retryWithNewKey` (a fully failed order has used up its key). It also builds a history entry with `toHistoryEntry`: pass the SMS counts there too, or the new entry differs from the one the server returns.
- `BroadcastModal` is unmounted when closed, so a `useRef` cannot survive a reopen.
- `PhoneOtpService` uses the same `SmsSender`. With AC9, asking for a phone code in sandbox mode returns an error instead of waiting for a code that never arrives. This is intended; check that the message is understandable and that `PhoneOtp*` tests still pass.

### Resend id (AC 6)

One module-level variable in `broadcastApi.js` or `BroadcastModal.jsx` is enough: the last order as a JSON string (area, run, risk, phase, message) and its id. Same order: same id. Different order: new id. Clear it after a known result (sent, `NO_RECIPIENTS`, `retryWithNewKey`), and keep it after an unknown result and after 409. It is lost on page reload: mark it with `shortcut:`; a cure on the server belongs to 4.48. Do not use `localStorage`.

Without the link to the content, the reused id would make the server refuse a *different* alert as a duplicate, which is worse than the current bug.

### Tests that post a broadcast without a phase

`AlertSubscriptionFlowApiTest`, `AlertSubscriptionLifecycleApiTest`, `AuthControllerTest`, `AuthorizationMatrixTest`, `BroadcastAdminApiTest`, `BroadcastBoundaryApiTest`, `BroadcastLifecycleApiTest`, `DeviceTokenFlowApiTest`, `ForecastReviewLifecycleApiTest`, `IntegrationFailureApiTest`, `NotificationAuditApiTest`, `NotificationServiceTest`, `PushAlertsApiTest`, `SmsBroadcastApiTest`, `StaffValidationMatrixTest`. Check each one; some already send it. Add the phase where the body is built; do not weaken an assertion to get a pass.

A test that expects 400, 403, 404 or 409 for another reason must still fail for *that* reason, so it needs a valid phase too.

### Ponytail guardrails

- No new class, interface, mapper, endpoint, dependency or migration. The text stays in `TwilioSmsSender.smsBody`; never copy a template into JavaScript.
- `BroadcastPreview` and `BroadcastHistoryItem` gain fields; no new DTO.
- Service boundary: core-api writes `core_schema` only and reads `gis_schema`. No call to another service.
- Native `<select>`, in the style the form already uses.

### Out of scope

- Sending in the background, retries, resuming after a restart, 30 s / 60 s measurement: Story 4.48. This story only makes the form honest about a timeout.
- A switch to turn SMS on or off per broadcast: the owner chose to show the exact text instead.
- Letting the admin edit the SMS text.
- The push title "CẢNH BÁO SẠT LỞ ĐẤT KHẨN CẤP (HIGH)" and the "trong 24h toi" window, which is fixed text and not read from the forecast.
- A live SMS to a consenting phone (4.39 AC8): done by the owner when closing 4.39.

### Testing

- Core, from the repo root (the test database is already set up):
  `MSYS_NO_PATHCONV=1 docker run --rm --network container:terrawatch-postgis -v "$(pwd -W)":/repo -v terrawatch-m2:/root/.m2 -w /repo/services/core-api -e AUTH_TEST_DATABASE_URL=jdbc:postgresql://localhost:5432/auth_story_1_1_test maven:3.9-eclipse-temurin-17-alpine mvn -B -q test`
- `AuthorizationMatrixTest` can fail in a full run with "too many clients"; run it alone before calling it a regression.
- Web: `npm test` in `apps/webgis`. Run `vite build` and Playwright in a scratch copy.
- No test may send a real SMS. Do not read or print `.env`. Never write a real phone number in code, logs or commits.

### Conflict risk

Open PR #139 edits `docs/API_SPECIFICATION.md`, and open PR #56 is about the broadcast screen. Merge main again before the pull request.

### Commit plan

1. docs: story and sprint status
2. feat(core): SMS wording by risk and phase (AC2)
3. fix(core): phase required, status covers SMS, exact SMS in preview (AC1, 3, 4)
4. feat(core): SMS counts in history (AC7)
5. fix(core): eSMS sandbox is the default and is not counted as sent (AC9, 10)
6. feat(webgis): phase, risk and exact SMS in the form (AC1, 2, 3, 5)
7. fix(webgis): unknown result and stable resend id (AC6)
8. fix(webgis): history and KPI count SMS and say "sent" (AC7, 8)
9. docs: API specification and Story 4.4 (AC11)

Each commit carries its own tests. Merge commits 3 and 6 to main together: the current form sends no phase and would get 400 from the new server.

### References

- [Source: _bmad-output/planning-artifacts/members/thuan-backend/epics.md#Story 4.46]
- [Source: _bmad-output/planning-artifacts/prd.md#FR4] (160-character limit, recipient preview; no all-clear from expired data)
- [Source: _bmad-output/implementation-artifacts/4-39-core-multi-phase-sms-alert-system.md], [4-45-sms-honest-content-and-demo-phone.md], [4-49-broadcast-exact-area-targeting.md]
- [Source: services/core-api/src/main/java/vn/terrawatch/core/service/NotificationService.java], [client/TwilioSmsSender.java], [client/EsmsSender.java], [config/SmsConfig.java], [repository/BroadcastRepository.java]
- [Source: apps/webgis/src/components/BroadcastModal.jsx], [src/api/broadcastApi.js], [src/api/broadcastHistory.js], [src/utils/broadcastReach.js], [src/utils/kpis.js]

## Dev Agent Record

### Agent Model Used

### Debug Log References

### Completion Notes List

### File List

## Change Log

- 2026-12-19: Story created (ready-for-dev).
