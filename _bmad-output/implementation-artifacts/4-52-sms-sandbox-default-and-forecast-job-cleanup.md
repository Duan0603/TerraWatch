---
baseline_commit: eabc883
---

# Story 4.52: SMS sandbox by default and forecast job cleanup

Status: done

<!-- Source: deferred-work.md (reviews of 4.45 and 4.47). Branch chore/thuan/sms-sandbox-and-forecast-job-cleanup from origin/main eabc883. No migration. -->

## Story

As the TerraWatch operator,
I want core-api to send no real SMS unless I ask for it, and the forecast job code to say what it does,
so that running the jar outside Docker never costs money by accident, and the job log never reports a failure as a success.

## Acceptance Criteria

1. **Sandbox unless asked.** With `ESMS_SANDBOX` unset, core-api runs eSMS in sandbox mode, whether it runs in Docker or as a plain jar. `ESMS_SANDBOX=0` still sends live SMS.
2. **No dead error handling.** `ForecastJobService` has no try/catch around `events.publishEvent`: `EventPublisher.publishEvent` already catches every exception, as `EventPublisherTest` proves.
3. **Honest job log.** When a job ends `UNAVAILABLE` because the AI answered "unavailable", the log says `UNAVAILABLE`, not `COMPLETED`.

## Tasks / Subtasks

- [x] **T1 (AC1):** `application.yml` `esms.sandbox: ${ESMS_SANDBOX:1}` and `SmsConfig` `@Value("${esms.sandbox:1}")`. Compose and `.env.example` already default to `1`.
- [x] **T2 (AC2):** delete the two try/catch blocks in `ForecastJobService` (`RAINFALL_INPUTS_UPDATED`, `HAZARD_FORECAST_READY`) and the two unit tests that mock a throwing publisher (`createJobSurvivesRedisFailure`, `redisFailureAfterPersistDoesNotLoseTheResult`).
- [x] **T3 (AC3):** the log line after the save prints `saved.getJobStatus()`. No new test: the stored `UNAVAILABLE` status is already tested, and log text is not asserted.
- [x] **T4:** run the forecast and SMS tests, then the core suite.

### Review Findings

- [x] [Review][Patch] Any value other than `1`/`true` still means live: an empty `ESMS_SANDBOX=` (Spring uses `""`, not the default) or a typo such as `yes` sends paid SMS. Go live only on an explicit `0`/`false`, and pin it with one assert per case in `TwilioSmsSenderTest` (AssertJ `extracting("sandbox")`) [services/core-api/src/main/java/vn/terrawatch/core/config/SmsConfig.java:41]

## Dev Notes

- `EventPublisher.publishEvent` wraps everything in `catch (Exception e)` and logs a warning, so the callers' own catch blocks never run. Only an `Error` escapes, which a `catch (Exception)` would not stop either.
- `ForecastControllerTest.redisFailureDoesNotUndoTheReviewAndNullReviewerPublishesEmptyId` tests the controller, not this service, and stays.
- `docker-compose.yml` already uses `${ESMS_SANDBOX:-1}`; the user's own `.env` may set `0` on purpose. That stays live.

### Out of scope

- `@Version` on `ForecastRun` (a detached merge can overwrite a change made during the AI call). It needs a `version` column, so migration V22, which would tie this branch to the 4.46 → 4.48 → 4.50 merge order. Kept in `deferred-work.md`.

## Dev Agent Record

### Agent Model Used

Claude Opus 5.5 (claude-opus-5-5)

### Completion Notes List

- AC1: both defaults are now `1`; live SMS needs an explicit `ESMS_SANDBOX=0`.
- AC2: two try/catch blocks and their two tests removed.
- AC3: the log prints the stored job status.

### File List

- services/core-api/src/main/resources/application.yml
- services/core-api/src/main/java/vn/terrawatch/core/config/SmsConfig.java
- services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java
- services/core-api/src/test/java/vn/terrawatch/core/service/ForecastJobServiceTest.java
- services/core-api/src/test/java/vn/terrawatch/core/client/TwilioSmsSenderTest.java
- _bmad-output/implementation-artifacts/4-52-sms-sandbox-default-and-forecast-job-cleanup.md (new)
- _bmad-output/implementation-artifacts/sprint-status.yaml
- _bmad-output/implementation-artifacts/deferred-work.md
- _bmad-output/planning-artifacts/members/thuan-backend/epics.md

## Change Log

- 2027-01-02: Story created and implemented; status review.
- 2027-01-02: Code review: 1 patch fixed (only an explicit 0/false sends live SMS); status done.
