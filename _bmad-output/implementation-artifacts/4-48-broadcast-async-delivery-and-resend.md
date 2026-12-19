---
baseline_commit: 15603f4
---

# Story 4.48: Asynchronous delivery and resend of failed alerts

Status: done

<!-- Source: planning-artifacts/members/thuan-backend/epics.md#Story 4.48. Builds on Story 4.46 (branch fix/thuan/broadcast-sms-matches-admin-intent). Owner: Thuận (core-api); Huy, please review the web part. -->

## Story

As an administrator alerting hundreds of residents,
I want the order to be stored at once and delivered in the background, with failed messages sent again,
so that the form never times out, no resident is silently skipped, and nobody is alerted twice.

## Acceptance Criteria

1. **Store, then send.** `POST /notifications/broadcast` stores the broadcast and one delivery task per phone or number in one transaction, then answers without waiting for any provider. `status` is `QUEUED` when there is something to send, `DISPATCHED` for a web/app inbox only order, and `NO_RECIPIENTS` as today. Push and SMS go out on background threads.
2. **Bounded resend.** A failure where the provider surely did not take the message is tried again after 30 s, 2 min and 10 min: 4 attempts at most, then `failed`. Permanent failures are not retried.
3. **Correct after a restart.** Tasks not started yet are sent after the restart. A task that was being sent when the service stopped is not sent again: it becomes `failed` with the reason "Không rõ kết quả (dịch vụ dừng khi đang gửi)". The counts always equal the delivery rows.
4. **Revoke stops sending.** Revoking ends every task that is not being sent at that moment, with the reason "Lệnh đã thu hồi". Tasks of an expired broadcast end the same way, with "Lệnh đã hết hiệu lực".
5. **The admin sees the real result.** The result screen shows "đang gửi" with the current counts until every task is finished, then the final result as in 4.46, with the reason for SMS failures. It never shows success while tasks are pending. History shows "ĐANG GỬI" for an unfinished order.
6. **Measured.** The time to submit all push and all SMS messages for a documented number of recipients is in the completion notes, with the conditions, against the 30 s push and 60 s SMS targets of epics.md, Story 4.4.

## Tasks / Subtasks

- [x] **Task 1: Migration V20 (AC 1, 2, 3)**
  - [x] `V20__alert_delivery_tasks.sql` in `services/core-api/src/main/resources/db/migration/`:
    - `alert_deliveries`: `attempts SMALLINT NOT NULL DEFAULT 0`, `next_attempt_at TIMESTAMPTZ` (NULL = nothing left to schedule)
    - `alert_broadcasts`: `sms_body TEXT`, so a resend carries the text the admin approved even if the area is renamed
    - partial index on `next_attempt_at` `WHERE status = 'pending'`
- [x] **Task 2: Which failures may be retried (AC 2)**
  - [x] Add `boolean retryable` and a factory `retry(String error)` to the `Result` of `FcmSender` and `SmsSender`; classify in the four senders by the table in Dev Notes. Unit tests per sender.
- [x] **Task 3: Store tasks, answer at once (AC 1)**
  - [x] `BroadcastRepository`: one `@Transactional` method stores the broadcast with its totals and all tasks (`pending`, `next_attempt_at = now()`), with a JDBC batch insert.
  - [x] `NotificationService.broadcastAlert` stores, starts the workers after the commit, and returns. Remove `sent`, `failed`, `sms_sent`, `sms_failed` and the first-error fields from the answer: they are not known yet.
- [x] **Task 4: Worker, resend, recovery (AC 1, 2, 3, 4)**
  - [x] New class `service/BroadcastDispatcher`: claim one task, send it, record the result, repeat until nothing is due. See Dev Notes for the SQL rules.
  - [x] A scheduled tick starts the workers when tasks are due and closes tasks that must not be sent (stuck, revoked, expired).
  - [x] `NotificationService.revoke` closes the pending tasks of that broadcast.
  - [x] Publish the live event `broadcasts` when a worker has finished its work, so open pages refresh.
- [x] **Task 5: Core tests (AC 1-4)**
  - [x] Set `alerts.workers=0` and a very long tick in `src/test/resources/application.properties`: sending then runs on the request thread, so the `@Transactional` API tests keep working. Move assertions on `sent`, `failed` and `status` from the answer to the history and the delivery rows; do not weaken them.
  - [x] New tests: retryable failure, then success on the next attempt; 4 attempts then `failed`; permanent failure sent once; revoke between attempts; expired broadcast; stuck task; unsent task picked up by the tick.
  - [x] One test with real threads and committed rows: 4 workers and 200 tasks, each recipient is sent exactly once and the counts equal the rows. It deletes its rows afterwards.
- [x] **Task 6: Web (AC 5)**
  - [x] `broadcastApi.js`: `sendBroadcast` no longer reads counts from the answer. Remove the `FAILED` and `retryWithNewKey` branch.
  - [x] `BroadcastModal.jsx`: after `QUEUED`, read `GET /notifications/broadcasts?limit=20` every 2 s until this order is finished or the form closes. When something failed, take the reason from the existing deliveries call.
  - [x] `broadcastHistory.js`: "ĐANG GỬI" when sent + failed is below the total. `adminAudit.js`: wording for `QUEUED`.
  - [x] Node and Playwright tests, with the API mocked.
- [x] **Task 7: Measure and document (AC 6)**
  - [x] Measure against a local stub of FCM and of the SMS gateway with a fixed delay; 500 phones and 500 numbers. Never against a real provider.
  - [x] Update `docs/API_SPECIFICATION.md` (send answer, history) and add the result to Story 4.4 as a dated note (its file has no AC11; the target is in epics.md, Story 4.4).

### Review Findings

- [x] [Review][Patch] The detail pane of the history keeps the first result it saw: after "Làm Mới", after reopening the dialog or after a revoke, a finished order still reads "ĐANG GỬI" and its recipients "Đang gửi" (AC5) [apps/webgis/src/components/BroadcastHistoryModal.jsx:37]
- [x] [Review][Patch] The result screen can show the green success heading with messages still in flight, when the order is revoked or expires at that moment without any failure (AC5) [apps/webgis/src/api/broadcastApi.js:78]
- [x] [Review][Patch] `ALERTS_WORKERS`, the advised setting for slow providers, never reaches the container: docker-compose.yml does not pass it [docker-compose.yml:60]
- [x] [Review][Patch] Delete the `onBroadcastSuccess` prop: no caller passes it [apps/webgis/src/components/BroadcastModal.jsx:201]
- [x] [Review][Defer] Two accounts with the same phone number get the same SMS twice on one phone [services/core-api/src/main/java/vn/terrawatch/core/repository/BroadcastRepository.java:60] — deferred, pre-existing

## Dev Notes

### Current behaviour

- `NotificationService.broadcastAlert` sends one message after another on the request thread. A send may take up to 10 s, the web form gives up after 10 s and the gateway after 60 s.
- A delivery row is written only after its send, and the counts only at the very end. A crash halfway leaves a broadcast with zero counts and no trace of who was missed.
- Every failure is final.

### One task, start to end

A task is an `alert_deliveries` row. No new table and no new enum value:

| State | `status` | `next_attempt_at` |
|---|---|---|
| waiting | `pending` | time of the next attempt |
| being sent | `pending` | NULL, with `sent_at` = claim time |
| finished | `sent` / `failed` | NULL |

- **Claim** in one statement: `UPDATE ... SET attempts = attempts + 1, next_attempt_at = NULL, sent_at = now() WHERE delivery_id = (SELECT ... FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING ...`. Only tasks that are due, of a broadcast that is `active` and still valid. Order by channel, then time: push has the shorter target and `app_push` sorts first.
- The claim commits before the send. No transaction stays open during a provider call.
- **Record** in one statement: update the row only while it is still `pending`, and in the same statement add 1 to the matching counter of the broadcast. Use `counter = counter + 1`; recounting the rows loses updates when two workers finish together.
- **Retryable failure with attempts left:** the row stays `pending` and gets a new `next_attempt_at`; the counters do not change. `error_message` keeps the last reason.
- **Stuck:** being sent for more than 5 minutes means the worker died (a send ends within 10 s per request). Close it as `failed`.
- Closing tasks (stuck, revoked, expired) must also move the counters, in the same statement.

### Sent twice or not at all

No provider here offers a "send once" key, so when the outcome is unknown there are only two choices: risk a second alert or risk a missing one. The epic says nothing is sent twice, so an unknown outcome is never retried. It is shown to the admin as failed with its reason.

| Result | Push (FCM) | SMS |
|---|---|---|
| Connection refused, connect timeout, unknown host | retry | retry |
| HTTP 429, 503 | retry | retry |
| HTTP 500 | retry (FCM documents it as "try again") | permanent |
| No answer in time after connecting, 502, 504 | permanent (unknown) | permanent (unknown) |
| Login to Google failed or timed out | retry (no message was sent yet) | n/a |
| Invalid token or number, other 4xx, eSMS code other than 100 | permanent | permanent |
| Sandbox, not configured, interrupted | permanent | permanent |

An unregistered FCM token is forgotten, as today.

### Threads

- The dispatcher owns a fixed pool of `alerts.workers` threads (default 8). It is a private field, not a Spring bean: an extra `Executor` bean switches off Spring Boot's `applicationTaskExecutor`, which `ForecastJobService` uses. Do not share that one either: slow forecast jobs would delay an alert.
- `alerts.workers=0` runs the work on the calling thread. It exists for the tests.
- The scheduled tick only starts workers. Sending on the scheduler thread would block the live-update heartbeat and the forecast poller.
- On shutdown stop claiming and wait a few seconds for the sends in progress.

### Preserve

- Everything from 4.46: required phase, wording, exact SMS in the preview, duplicate `eventId` gives 409, no second alert after a lost answer.
- `NO_RECIPIENTS` stores nothing. The inbox (`GET /alerts/broadcasts`) shows the order immediately, not after the sending.
- Phone numbers and tokens stay out of the logs. `DeliveryItem` has no token.
- `PhoneOtpService` uses the same `SmsSender` and stays synchronous, without retry.

### Ponytail guardrails

- Scheduling is already enabled (`TerraWatchCoreApplication`); follow the shape of `ForecastRecoveryPoller`. No queue library, no Redis queue, no Spring Retry, no JPA entity: `JdbcTemplate` as in the rest of `BroadcastRepository`.
- One new class. Attempts and delays are constants; only the number of workers and the tick interval are settings.
- No new endpoint. No change to `BroadcastHistoryItem`: pending = total - sent - failed.
- core-api writes `core_schema` only.

### Out of scope

- Delivery receipts from the providers ("delivered"), per-provider rate limits, a manual "send again" button.
- The resend id lost on page reload (4.46 shortcut): with an answer in well under a second, the lost-answer case is rare. Keep the shortcut comment, without "4.48" in it.
- The phone screen that shows low risk as "CAO (HIGH)" (Quân).

### Testing

- Same commands as Story 4.46. `AuthorizationMatrixTest` may fail in a full run with "too many clients"; run it alone before calling it a regression.
- Do not add a Spring context for the thread test if it can be avoided: each one holds a connection pool.
- V20 must also be applied to a copy of an existing database with old broadcasts, not only to an empty one.
- Run the measurement with nothing else running.

### Dependencies and conflicts

- Branch from 4.46, and open the pull request after 4.46 is merged.
- V20 is the next free migration number. Check main again before the pull request: Flyway fails on a duplicate number.
- Deploy server and web together: the old form reads counts that the new answer no longer has.

### Commit plan

1. docs: story and sprint status
2. feat(db): V20
3. feat(core): retryable failures in the senders (AC2)
4. feat(core): delivery tasks, background sending, resend, recovery, revoke, with tests (AC1-4)
5. feat(webgis): live result of an order (AC5)
6. docs: measurement, API specification, Story 4.4 (AC6)

### References

- [Source: _bmad-output/planning-artifacts/members/thuan-backend/epics.md#Story 4.48]
- [Source: _bmad-output/planning-artifacts/prd.md#FR4] (persist tasks per recipient and channel, bounded retry, 30 s and 60 s)
- [Source: _bmad-output/implementation-artifacts/4-46-broadcast-sms-matches-admin-intent.md], [4-47-forecast-job-execution-correctness.md] (claim committed before the call)
- [Source: services/core-api/src/main/java/vn/terrawatch/core/service/NotificationService.java], [service/ForecastRecoveryPoller.java], [repository/BroadcastRepository.java], [client/]
- [Source: apps/webgis/src/components/BroadcastModal.jsx], [src/api/broadcastApi.js], [src/api/broadcastHistory.js], [src/utils/adminAudit.js]

## Dev Agent Record

### Agent Model Used

Claude Opus 5.5

### Debug Log References

- Core full run on the final code: 2022 tests, 0 failures, 1 error (`AuthorizationMatrixTest`, the known "too many clients"; alone 266/266). With the row lock removed from the claim, the 200-message test fails, so it does guard against a double send.
- Web: `npm test` passes, `vite build` passes, 44/44 mocked browser tests (broadcast, history, web alerts, emergency prompt, dialogs, navbar).
- V20 applied to a throwaway copy of the development database (at V19, 8 broadcasts, 8 deliveries): the old rows are unchanged and none becomes a task. The copy was dropped.

### Completion Notes List

- **Measured (AC6), 500 phones and 500 numbers, 8 workers, PostgreSQL in Docker on the development PC, nothing else running.** The real `GoogleFcmSender` and `TwilioSmsSender` called a stub on localhost with a fixed delay. Times count from the start of the request; push goes first.

  | Provider delay | Answer to the admin | All push submitted (target 30 s) | All SMS submitted (target 60 s) |
  |---|---|---|---|
  | 200 ms (two runs) | 115 ms, 43 ms | 16.3 s, 15.9 s | 31.7 s, 31.4 s |
  | 450 ms | 38 ms | 31.9 s | 62.8 s |

  Besides the provider delay each message costs about 55 ms here (claim and result are separate commits). With slower providers or more recipients raise `ALERTS_WORKERS` (in `.env`). Real providers were not measured.
- The pool has no queue: when all workers are busy a start is dropped, because running workers go on until nothing is due and the tick (every 5 s) picks up the rest.
- A live event `broadcasts` is now published when the order is stored and again when a worker finishes, so one order gives more than one event.
- Revoke and the tick use the same statement to end tasks. A resend that was in flight during the revoke is ended by the next tick.
- Beyond the task list, needed for AC5: `channel` in the per-recipient results (otherwise the reason of an SMS failure cannot be told from a push failure), and the recipients table shows a waiting message as "Đang gửi" instead of "Thất bại".
- Orders cut off by a crash before this story have no task rows and stay below their total. They read "ĐANG GỬI" until they expire (24 h), then "GỬI THẤT BẠI"; the development database has none.
- Known limit: the JDK request timeout ends when the answer headers arrive. A provider that sends headers and then stalls keeps a worker busy; the task is still closed after 5 minutes.
- No real SMS or push was sent by any test.

### File List

- .env.example
- _bmad-output/implementation-artifacts/4-4-admin-emergency-alert-broadcast-sms-app-push-notification.md
- _bmad-output/implementation-artifacts/4-48-broadcast-async-delivery-and-resend.md
- _bmad-output/implementation-artifacts/deferred-work.md
- _bmad-output/implementation-artifacts/sprint-status.yaml
- apps/webgis/e2e/broadcast.spec.js
- apps/webgis/e2e/broadcasthistory.spec.js
- apps/webgis/src/api/broadcastApi.js
- apps/webgis/src/api/broadcastHistory.js
- apps/webgis/src/components/BroadcastHistoryModal.jsx
- apps/webgis/src/components/BroadcastModal.jsx
- apps/webgis/src/pages/DashboardPage.jsx
- apps/webgis/src/types/components.d.ts
- apps/webgis/src/utils/adminAudit.js
- apps/webgis/src/utils/broadcastReach.js
- apps/webgis/tests/test-admin-audit.mjs
- apps/webgis/tests/test-alert-subscriptions.mjs
- apps/webgis/tests/test-broadcast-history.mjs
- docker-compose.yml
- docs/API_SPECIFICATION.md
- services/core-api/src/main/java/vn/terrawatch/core/client/EsmsSender.java
- services/core-api/src/main/java/vn/terrawatch/core/client/FcmSender.java
- services/core-api/src/main/java/vn/terrawatch/core/client/GoogleFcmSender.java
- services/core-api/src/main/java/vn/terrawatch/core/client/SmsGateSender.java
- services/core-api/src/main/java/vn/terrawatch/core/client/SmsSender.java
- services/core-api/src/main/java/vn/terrawatch/core/client/TwilioSmsSender.java
- services/core-api/src/main/java/vn/terrawatch/core/controller/NotificationController.java
- services/core-api/src/main/java/vn/terrawatch/core/repository/BroadcastRepository.java
- services/core-api/src/main/java/vn/terrawatch/core/service/BroadcastDispatcher.java
- services/core-api/src/main/java/vn/terrawatch/core/service/NotificationService.java
- services/core-api/src/main/resources/db/migration/V20__alert_delivery_tasks.sql
- services/core-api/src/test/java/vn/terrawatch/core/client/EsmsSenderTest.java
- services/core-api/src/test/java/vn/terrawatch/core/client/GoogleFcmSenderGapsTest.java
- services/core-api/src/test/java/vn/terrawatch/core/client/SmsGateSenderTest.java
- services/core-api/src/test/java/vn/terrawatch/core/client/TwilioSmsSenderTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/AlertSubscriptionFlowApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/AlertSubscriptionLifecycleApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/BroadcastAdminApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/BroadcastBoundaryApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/BroadcastDispatcherTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/BroadcastLifecycleApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/BroadcastPairwiseApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/FlowTestBase.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/IntegrationFailureApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/NotificationAuditApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/PushAlertsApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/SmsBroadcastApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/service/NotificationServiceTest.java
- services/core-api/src/test/resources/application.properties

## Change Log

- 2026-12-19: Story created (ready-for-dev).
- 2026-12-19: Implemented, AC1-6; status review.
- 2026-12-19: Code review, 4 findings resolved: the history detail follows a refresh and a revoke, no success heading while messages are in flight, `ALERTS_WORKERS` reaches the container, unused prop deleted. One item deferred (shared phone numbers). Web 45/45 browser tests; core-api code unchanged since its full run. Status done.
