---
baseline_commit: c4c0171
---

# Story 4.47: Forecast jobs that run, retry and notify correctly

Status: done

<!-- Follow-up to Story 4.1: its AC1–AC3 are not met in practice. Source: _bmad-output/planning-artifacts/members/thuan-backend/epics.md#Story 4.47 -->

## Story

As an officer creating a forecast job,
I want the job to start at once, retry a bounded number of times and announce only results that are really stored,
so that forecasts arrive in seconds rather than after the 5-minute recovery poll, a failing job ends as `failed` instead of retrying forever, and no consumer reads a row that is not committed yet.

## Acceptance Criteria

1. **Prompt start:** a created job starts executing straight after its row commits, without waiting for the recovery poller. Today nothing consumes `RAINFALL_INPUTS_UPDATED`: the ai-service listener only handles `SATELLITE_SCENE_INGESTED`.
2. **Bounded retry:** the RUNNING status and the incremented `retry_count` are committed before the AI call. An exception during or after the AI call cannot reset the counter, so `max_retries` (3) is always reached and the run ends `failed`.
3. **Publish after commit:** `RAINFALL_INPUTS_UPDATED` and `HAZARD_FORECAST_READY` are published only after the row they describe is committed.
4. **No transaction across the AI call:** the AI HTTP call (connect timeout 5 s, read timeout 30 s) does not hold a database transaction or connection open.
5. **Stuck detection by start time:** the recovery poller treats a job as stuck by the time it started (`started_at`). It falls back to `created_at` only for a job that never started.
6. **Concurrent idempotent create:** two concurrent creates with the same idempotency key return the same run. They never return a 500 and never produce a second row.
7. **Real-DB test:** an integration test on the real test database, **without** a test-managed transaction, covers both of these:
   - rollback-then-retry: the AI call throws, `retry_count` stays incremented, and the run reaches `failed` at `max_retries`;
   - publish-after-commit: when the event fires, the row is already visible as `completed` from another connection.

## Tasks / Subtasks

- [x] **T1. Commit each step on its own; drop the long transaction** (AC: 2, 3, 4)
  - [x] Remove `@Transactional` from `ForecastJobService.createJob` and `ForecastJobService.executeJob`. Every `repo.save` / `repo.saveAndFlush` then commits in its own transaction: Spring Data's `SimpleJpaRepository` is `@Transactional`.
  - [x] Keep the current order in `executeJob`: claim (RUNNING + `startedAt` + `retryCount+1`) → `repo.save` (committed) → AI call (no transaction) → `repo.save` of the result (committed) → `HAZARD_FORECAST_READY`.
  - [x] Do not catch the AI exception. It still reaches the caller, as `ForecastJobLifecycleApiTest.anExceptionFromTheAiClientIsNotTurnedIntoAResult` expects. The committed claim is what makes the retry bounded.
  - [x] Javadoc, one line: both methods must not be called inside a caller's transaction. Their only callers are `ForecastController.createJob` and `ForecastRecoveryPoller`, and neither is transactional.
- [x] **T2. Run the job straight after create** (AC: 1, 3)
  - [x] Inject Spring Boot's auto-configured executor with `@Qualifier("applicationTaskExecutor") TaskExecutor`. `@EnableScheduling` also registers `taskScheduler`, which is a `TaskExecutor` too, so the qualifier is needed.
  - [x] In `createJob`, after `saveAndFlush` returns (the row is committed), keep the `RAINFALL_INPUTS_UPDATED` publish. Then submit `executeJob(id)` followed by `live.publish("queue")`, the same pair `ForecastRecoveryPoller` runs. Catch and log any exception inside the task, as the poller does.
  - [x] An idempotent hit returns the existing run and submits nothing (unchanged).
  - [x] Inject `LiveUpdateHub` into `ForecastJobService`. It only holds SSE emitters, so there is no cycle.
- [x] **T3. Concurrent create returns the same run** (AC: 6)
  - [x] Wrap `repo.saveAndFlush(run)` in `try { … } catch (DataIntegrityViolationException e) { return repo.findByIdempotencyKey(key).orElseThrow(() -> e); }`. The partial unique index `idx_forecast_runs_idempotency` (V8) already rejects the second insert. No new migration.
  - [x] The loser of the race submits nothing and publishes nothing.
- [x] **T4. Stuck detection by start time** (AC: 5)
  - [x] `ForecastRunJpaRepository.findStuckJobs`: change `f.createdAt < :cutoff` to `COALESCE(f.startedAt, f.createdAt) < :cutoff`. JPQL supports `COALESCE`. Update the log text in `ForecastRecoveryPoller` ("older than" → "started more than").
- [x] **T5. Keep the existing tests green** (AC: all)
  - [x] `ForecastJobServiceTest`: the constructor gains `TaskExecutor` and `LiveUpdateHub`.
    - Pass a capturing executor (`List<Runnable> tasks; tasks::add`) so the `createJob` tests stay isolated.
    - Assert one task is submitted on a new create and none on an idempotent hit.
  - [x] Add a unit test: `findByIdempotencyKey` is empty → `saveAndFlush` throws `DataIntegrityViolationException` → the second `findByIdempotencyKey` returns the winner, and nothing is submitted or published.
  - [x] `ForecastRunJpaRepositoryDbTest`: add one case for a `running` row created 10 min ago but started 1 min ago. It is **not** stuck.
  - [x] Leave the `@Transactional` `FlowTestBase` tests unchanged. Their writes join the test transaction and are never committed, so a task submitted from `createJob` sees no row and calls no AI. `verifyNoInteractions(ai)` in `repeatedCreateReturnsTheSameRunInItsCurrentState` stays true.
- [x] **T6. Real-DB commit test** (AC: 1, 2, 3, 6, 7)
  - [x] New `controller/ForecastJobCommitApiTest extends FlowTestBase` annotated `@Transactional(propagation = Propagation.NOT_SUPPORTED)`. It reuses the base's mocks (`ai`, `events`) and Spring context, and gives the test no transaction, so every write is really committed.
  - [x] `@AfterEach` deletes the test's `forecast_runs` rows, then its `gis_schema.spatial_assessment_units` row. Copy the `unit()` insert from `ForecastJobLifecycleApiTest`.
  - [x] **Prompt start:** `POST /api/v1/forecasts` as officer with the AI stubbed valid. Check `verify(ai, timeout(5_000)).requestForecast(anyMap())` and that the row ends `completed`. Use Mockito's `timeout`; no Awaitility.
  - [x] **Publish after commit:** a `doAnswer` on `events.publishEvent(eq("HAZARD_FORECAST_READY"), anyMap())` reads `job_status` with `jdbc`, a separate connection that only sees committed data. It must already be `completed`.
  - [x] **Rollback then retry:** the AI throws. Call `jobs.executeJob(id)` 3 times, then a 4th time. Expect `retry_count` to be 1, 2 and 3 in the DB after each call, then `job_status = failed`.
  - [x] **Concurrent create:** 2 threads start on a `CountDownLatch` and call `jobs.createJob(...)` with the same arguments. They get the same `runId`, and exactly 1 row exists. This is best effort for the race; T3's unit test proves the catch branch deterministically.

- [x] **T7. (User decision 2026-12-18, folded in) An unavailable AI answer is not announced** (AC: 3)
  - [x] `executeJob` returns before `HAZARD_FORECAST_READY` unless the run is `COMPLETED`; `ForecastJobLifecycleApiTest.anUnavailableAiAnswerDoesNotAnnounceAReadyForecast` is no longer `@Disabled`, and the unit test asserts no event either.

### Review Findings

- [x] [Review][Patch] An AI answer `{"availability":"unavailable"}` without `unavailability_reason` stays `COMPLETED` and is still announced as `HAZARD_FORECAST_READY`; guard the publish on availability too (T7 intent) [services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java:168]
- [x] [Review][Patch] Javadoc does not warn callers that both methods must not run inside a caller's transaction (spec T1); a future transactional caller would silently bring back the AC3 bug [services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java:46,102]
- [x] [Review][Patch] Ponytail: the two near-identical `doAnswer` stubs can be one `publishEvent(anyString(), anyMap())` stub prefixed with the event type [services/core-api/src/test/java/vn/terrawatch/core/controller/ForecastJobCommitApiTest.java:68]
- [x] [Review][Patch] Ponytail: `ConcurrentHashMap.newKeySet()` is not needed, `unit()` only runs on the test thread; use `new HashSet<>()` [services/core-api/src/test/java/vn/terrawatch/core/controller/ForecastJobCommitApiTest.java:41]
- [x] [Review][Defer] The try/catch around both `events.publishEvent` calls is dead: `EventPublisher.publishEvent` already catches every exception [services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java:81,172] — deferred, pre-existing
- [x] [Review][Defer] The result `repo.save(run)` merges the whole detached entity, so a change made to the row during the AI call (e.g. deactivation) would be overwritten; no `@Version` [services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java:165] — deferred, pre-existing
- [x] [Review][Defer] The log line says `COMPLETED` for runs that ended `UNAVAILABLE` [services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java:166] — deferred, pre-existing

## Dev Notes

### Current state (read before editing)

- [services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java](services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java)
  - `createJob` is `@Transactional`. It checks the idempotency key, calls `saveAndFlush`, then publishes `RAINFALL_INPUTS_UPDATED` **inside** the transaction (AC3 bug). Two concurrent calls both miss the check, and the second insert hits the unique index → `DataIntegrityViolationException` → 500 (AC6 bug).
  - `executeJob` is `@Transactional` for its whole body:
    - The claim `save`, the AI call (up to 30 s) and the result `save` are one transaction (AC4 bug).
    - An AI exception rolls back the claim, so `retry_count` returns to its old value and the poller retries forever (AC2 bug).
    - `HAZARD_FORECAST_READY` is published before the commit (AC3 bug).
- [services/core-api/src/main/java/vn/terrawatch/core/service/ForecastRecoveryPoller.java](services/core-api/src/main/java/vn/terrawatch/core/service/ForecastRecoveryPoller.java): every 60 s it selects `pending`/`running` rows with `created_at` older than 5 min, then runs `executeJob` and `live.publish("queue")` for each. A fresh job therefore waits 5–6 min (AC1 bug).
- [services/core-api/src/main/java/vn/terrawatch/core/repository/ForecastRunJpaRepository.java](services/core-api/src/main/java/vn/terrawatch/core/repository/ForecastRunJpaRepository.java): `findStuckJobs` filters on `createdAt` (AC5 bug).
- [services/core-api/src/main/java/vn/terrawatch/core/client/AiServiceClient.java](services/core-api/src/main/java/vn/terrawatch/core/client/AiServiceClient.java): `requestForecast` is behind `@CircuitBreaker` with a fallback that returns `null` → the run becomes `UNAVAILABLE` (terminal, not retried). That is unchanged. Retries happen only for exceptions that escape the fallback.
- [services/core-api/src/main/java/vn/terrawatch/core/event/EventPublisher.java](services/core-api/src/main/java/vn/terrawatch/core/event/EventPublisher.java) already swallows Redis errors. The service's extra try/catch stays as it is: out of scope.

### What must be preserved

- DB-first, event-second; never fabricate a forecast (architecture §"Optional notification names": events supplement, not replace, record retrieval).
- The 202 response shape of `POST /api/v1/forecasts` and the idempotent-hit behaviour (`ForecastJobLifecycleApiTest.repeatedCreateReturnsTheSameRunInItsCurrentState`).
- A COMPLETED run is skipped, and `retryCount >= maxRetries` → `FAILED` with `last_error = "Max retries exceeded"`.
- The recovery poller stays the safety net for restarts and lost tasks.

### Ponytail guardrails

- No new class except the test. No outbox table, `@Async` config, `ApplicationEvent` type, `TransactionTemplate` or new migration: removing `@Transactional` already gives commit-per-save.
- No new dependency: `TaskExecutor` comes from Spring Boot 3.2 `TaskExecutionAutoConfiguration`, and `timeout()` from Mockito.
- Stay inside core-api and `core_schema`. No change to ai-service: it keeps ignoring `RAINFALL_INPUTS_UPDATED`, which remains an optional notification per the architecture.
- `shortcut: no row lock on the claim; the immediate task and the poller can both run one job only if an AI call outlives the 5-min stuck timeout (read timeout is 30 s). Add a conditional UPDATE … WHERE job_status claim if the timeout ever grows.` Put this comment on the claim in `executeJob`.

### Out of scope (say so, do not fix)

- `@Disabled` `ForecastJobLifecycleApiTest.anUnavailableAiAnswerDoesNotAnnounceAReadyForecast`: an `unavailable` AI answer still publishes `HAZARD_FORECAST_READY`. It is not in this story's ACs; see Questions.
- The idempotency key contains the current hour, so a pair of creates on either side of an hour boundary makes 2 runs (existing ponytail note in the lifecycle test).

### Testing

- Run in Docker, because `mvnw.cmd` fails under the "Đồ Án" path. Mount the whole repo:
  `MSYS_NO_PATHCONV=1 docker run --rm --network container:terrawatch-postgis -v "$(pwd -W)":/repo -v terrawatch-m2:/root/.m2 -w /repo/services/core-api -e AUTH_TEST_DATABASE_URL=jdbc:postgresql://localhost:5432/auth_story_1_1_test maven:3.9-eclipse-temurin-17-alpine mvn -B -q test`
- `AuthorizationMatrixTest` can fail intermittently in the full run with "too many clients"; rerun it alone.
- The NOT_SUPPORTED test commits real rows, so each test must clean them in `@AfterEach`. Use unique `FJOB_…` unit ids.

### Commit plan (scratch/thuan-commit-strategy.md: 1 AC ≈ 1 commit, never `git add .`, ask before every git command)

1. `fix(forecast): commit job claim and result outside one transaction` (T1, T5 unit fixes): AC2, AC3, AC4
2. `feat(forecast): start a created job immediately` (T2): AC1
3. `fix(forecast): return the same run for a concurrent idempotent create` (T3 + unit test): AC6
4. `fix(forecast): detect stuck jobs by start time` (T4 + DB test case): AC5
5. `test(forecast): real-DB commit and retry test` (T6): AC7
6. `docs(bmad): complete Story 4.47`

### References

- [Source: _bmad-output/planning-artifacts/members/thuan-backend/epics.md#Story 4.47]
- [Source: _bmad-output/planning-artifacts/architecture.md line 77: optional notification names]
- [Source: _bmad-output/implementation-artifacts/4-1-persisted-forecast-jobs-redis-events-resilience.md: AC1–AC3]
- [Source: services/core-api/src/main/resources/db/migration/V8__forecast_job_orchestration.sql: `idx_forecast_runs_idempotency`, `retry_count`, `max_retries`]
- [Source: services/core-api/src/test/java/vn/terrawatch/core/controller/FlowTestBase.java: `@SpringBootTest @Transactional`, mocks `ai`, `events`]

## Dev Agent Record

### Agent Model Used

Claude Opus 5.5 (claude-opus-5-5)

### Debug Log References

- First run of the forecast tests: 2 failures in `IntegrationFailureApiTest`. They polled again at once after a failed attempt; with AC5 a job that has just started is not stuck yet. Fixed in the test by moving `started_at` 10 min back between polls (`timeoutPasses`), which is what the poller sees once the timeout passes.
- Full suite: 2008 run, 0 failures, 6 skipped, 1 error = `AuthorizationMatrixTest` context load ("too many clients", 19 occurrences, known flake); rerun alone: 266/266 pass.

### Completion Notes List

- Ultimate context engine analysis completed - comprehensive developer guide created
- `ForecastJobService`: `@Transactional` removed from `createJob` and `executeJob`, so each save commits on its own: the RUNNING claim and `retry_count` survive an AI failure, no transaction spans the AI call, and both events go out after the row is committed (AC2–AC4).
- `createJob` submits `executeJob` + `live.publish("queue")` to Spring Boot's `applicationTaskExecutor` straight after the row commits (AC1); a `DataIntegrityViolationException` from the idempotency index returns the winning run, with no event and no run started (AC6).
- `findStuckJobs` uses `COALESCE(startedAt, createdAt)` (AC5). User-requested extra (T7): an unavailable answer no longer publishes `HAZARD_FORECAST_READY`.
- New `ForecastJobCommitApiTest` (no test transaction, real commits) covers immediate start + publish-after-commit, AI failure → retry 1/2/3 → failed, and two concurrent creates → one row (AC7).
- Deviations: the immediate-start test calls `jobs.createJob` instead of `POST /api/v1/forecasts`, because `FlowTestBase.call` flushes the EntityManager, which needs a transaction (the controller only delegates). Tests were written with the code, not run red first.

### File List

- services/core-api/src/main/java/vn/terrawatch/core/service/ForecastJobService.java
- services/core-api/src/main/java/vn/terrawatch/core/service/ForecastRecoveryPoller.java
- services/core-api/src/main/java/vn/terrawatch/core/repository/ForecastRunJpaRepository.java
- services/core-api/src/test/java/vn/terrawatch/core/service/ForecastJobServiceTest.java
- services/core-api/src/test/java/vn/terrawatch/core/repository/ForecastRunJpaRepositoryDbTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/ForecastJobLifecycleApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/IntegrationFailureApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/ForecastJobCommitApiTest.java (new)
- _bmad-output/implementation-artifacts/4-47-forecast-job-execution-correctness.md
- _bmad-output/implementation-artifacts/sprint-status.yaml

## Change Log

- 2026-12-18: Story created (ready-for-dev).
- 2026-12-18: Implemented T1–T7; forecast jobs commit per step, start at once, retry bounded, announce only committed completed runs. Status → review.
- 2026-12-18: Code review (BMAD + Ponytail): 4 patches applied (unavailable-without-reason not announced + unit test, caller-transaction Javadoc, one publish stub, plain HashSet), 3 deferred to deferred-work.md, 3 dismissed. Status → done.
