---
baseline_commit: 08fd164
---

# Story 4.49: Exact broadcast targeting

Status: done

<!-- Follow-up to Story 4.4 (review 2026-12-17). Source: epics.md#Story 4.49 on branch fix/thuan/sms-real-content-and-demo-phone (not yet on main). -->

## Story

As an admin sending an emergency alert,
I want the alert to reach exactly the one monitoring area I selected,
so that no resident of a neighbouring area with a similar name is sent an evacuation order or charged an SMS by mistake.

## Acceptance Criteria

1. **areaId required, name matching removed:** a broadcast requires `areaId`. The `targetArea` name match is removed: the substring match `name.contains(target) || target.contains(name)`, and the exact-name match along with it. Today, typing "Sa" reaches "Sa Pa" and "Sa Pa Town" together.
2. **Unknown area rejected:** a request without `areaId` returns **400**. An `areaId` that does not exist or is inactive returns **404**. In both cases nothing is stored and no push or SMS is sent.
3. **Stored area matches recipients:** the `alert_broadcasts.area_id` that is stored is exactly the area whose subscribers were selected as recipients. Today the recipients come from **all** matched areas but only `areas.get(0)` is stored.

## Tasks / Subtasks

- [x] **T1. Resolve one active area by id** (AC: 1, 2, 3)
  - [x] `NotificationService`: delete `matchAreas`. Add a private `Area activeArea(Integer areaId)`:
    - `null` → `ResponseStatusException(BAD_REQUEST, "areaId is required")`
    - otherwise the existing `preview` lookup: `broadcasts.activeAreas()` filtered by id, `.orElseThrow(() -> new ResponseStatusException(NOT_FOUND, "No active monitoring area with that id"))`
  - [x] `preview(int areaId)` reuses the same method instead of its own copy.
  - [x] In `broadcastAlert`, resolve `Area area = activeArea(req.areaId())` **before** `broadcasts.insert` and any send. Place it right after the risk/phase/run validation so that a bad request fails before any I/O.
    - Then use `List.of(area.id())` for `recipients`, `smsRecipients` and `audience`.
    - Drop the three `areas.isEmpty() ? … :` guards and the later `Area area = areas.get(0)`.
    - The stored `area.id()` is then by construction the area the recipients came from (AC3).
  - [x] Keep `NO_RECIPIENTS` (200, nothing stored) for a valid area that simply has no subscribers. `NotificationAuditApiTest` and `BroadcastPairwiseApiTest` rely on it.
  - [x] Log line: log `req.areaId()` instead of `req.targetArea()`.
- [x] **T2. Drop `targetArea` from the request** (AC: 1)
  - [x] `BroadcastAlertRequest`: remove the `targetArea` component and update the Javadoc to say `areaId` is required.
  - [x] Spring Boot's default ObjectMapper ignores unknown JSON properties (no `FAIL_ON_UNKNOWN_PROPERTIES` override in `application.yml`), so an old client that still sends `targetArea` gets the 400 from T1, not a parse error.
  - [x] The web form already sends `areaId` (`apps/webgis/src/api/broadcastApi.js` `sendBroadcast`). Mobile has no broadcast call. No client change is needed.
- [x] **T3. Update the tests that targeted by name** (AC: 1, 2)
  - [x] `NotificationServiceTest`:
    - The `req(...)` helper drops its `area` name parameter. Callers that passed `"Sa Pa"` / `"Mu Cang Chai"` pass `areaId` `2` / `1` (the ids `activeAreas()` returns in `setUp`).
    - Delete `areaIdWinsOverTargetAreaName` and `exactNameBeatsSubstringAndSubstringMatchesBothDirections`.
    - Rewrite `noMatchingAreaOrNoRecipientsStoresAndSendsNothing`:
      - missing `areaId` → 400
      - unknown id `99` → 404
      - in both cases `insert` is never called and fcm/sms get no interaction
      - the valid-area-without-subscribers part stays `NO_RECIPIENTS`
  - [x] `AuthControllerTest.broadcastIsRestrictedToAdminRole` sends only `targetArea` and expects the admin to get 200. Send `"areaId", -1` and expect **404**: the admin passes authorization and reaches the service. citizen and officer still get 403 and anonymous 401.
- [x] **T4. Real-DB proof that look-alike names are not reached** (AC: 1, 3)
  - [x] Add one test to `BroadcastBoundaryApiTest` (FlowTestBase, test transaction):
    - Setup: `seedArea("Sa Pa", true)` and `seedArea("Sa Pa Town", true)`, each with one subscriber via `subscribe(...)` with push on.
    - POST with the first `areaId`.
    - Expect: `fcm.send` called once, with only the first subscriber's token; the stored `alert_broadcasts.area_id` equals the first area id.
  - [x] Add one case: an inactive area (`seedArea(name, false)`) → 404, and no `alert_broadcasts` row for it.

### Review Findings

- [x] [Review][Patch] The API spec still documents the removed name match ("`areaId`, else `targetArea` name match") for the broadcast endpoint [docs/API_SPECIFICATION.md:17]
- [x] [Review][Defer] Test-condition rows IV-BRD-015/016/017 describe input checks on `BroadcastAlertRequest.targetArea`, a field that no longer exists [docs/test-cases/test-conditions.csv:804-806] — deferred, QA catalogue owned outside this story

## Dev Notes

### Current state (read before editing)

- [services/core-api/src/main/java/vn/terrawatch/core/service/NotificationService.java](services/core-api/src/main/java/vn/terrawatch/core/service/NotificationService.java)
  - `broadcastAlert` validates `riskLevel`, `incidentPhase` and the optional `runId` (409 if the run is not citable), then calls `matchAreas(req)`.
  - `matchAreas` order:
    1. `areaId` filter.
    2. Otherwise an exact case-insensitive name match.
    3. Otherwise a **two-way substring** match.

    It can return several areas, and recipients are gathered from all of them.
  - `insert` stores only `areas.get(0).id()`, and the SMS text uses `areas.get(0).name()` (AC3 bug).
  - With no match it returns 200 `NO_RECIPIENTS`, so an unknown area is indistinguishable from an empty one (AC2 bug).
  - `preview(int areaId)` already does the exact lookup this story needs, with a 404 message.
- [services/core-api/src/main/java/vn/terrawatch/core/dto/BroadcastAlertRequest.java](services/core-api/src/main/java/vn/terrawatch/core/dto/BroadcastAlertRequest.java): the record has `targetArea` and `areaId`. Only `NotificationService` reads `targetArea` (log line and `matchAreas`).
- [services/core-api/src/main/java/vn/terrawatch/core/controller/NotificationController.java](services/core-api/src/main/java/vn/terrawatch/core/controller/NotificationController.java): the audit detail already writes `area=<request.areaId()>`, which stays correct. A thrown `ResponseStatusException` skips the audit and `live.publish`, the same as the existing 400/409 paths.

### What must be preserved

- Validation order and codes: invalid riskLevel or phase → 400, malformed runId → 400, uncitable run → 409, duplicate eventId → 409.
- `NO_RECIPIENTS` 200 for an active area with nobody to reach (audit row with `target_id` NULL).
- Push/SMS delivery rows, counts, `status` (`DISPATCHED`/`PARTIAL`/`FAILED`) and the SMS body built from `area.name()`.

### Ponytail guardrails

- No new class, DTO, migration or query. `activeAreas()` already exists, and the new helper replaces `matchAreas` and the duplicate in `preview`: net code shrinks.
- No PostGIS run→area resolution: the user decided (2026-12-18) to skip the "or an approved runId that resolves to one area" branch, since no client sends `runId` without `areaId`. `runId` stays a citation only.
- Stay in core-api. `gis_schema.monitoring_areas` is already read by `BroadcastRepository`, so this adds no new cross-schema access.

### Out of scope

- Story 4.46 (SMS text by phase/risk, status that reflects SMS) touches the same method. Keep this diff to area resolution so the two merge cleanly.
- No check that a cited `runId`'s unit lies inside `areaId`.

### Testing

- Run in Docker, mounting the whole repo:
  `MSYS_NO_PATHCONV=1 docker run --rm --network container:terrawatch-postgis -v "$(pwd -W)":/repo -v terrawatch-m2:/root/.m2 -w /repo/services/core-api -e AUTH_TEST_DATABASE_URL=jdbc:postgresql://localhost:5432/auth_story_1_1_test maven:3.9-eclipse-temurin-17-alpine mvn -B -q test`
- `AuthorizationMatrixTest` can fail in the full run with "too many clients"; rerun it alone.
- Grep for other broadcast callers before finishing: `grep -rn "notifications/broadcast" services/core-api/src/test`. All of them send `areaId` except `AuthControllerTest` (T3).

### Commit plan (1 AC ≈ 1 commit, never `git add .`, ask before every git command)

1. `fix(broadcast): require an active areaId and drop name matching` (T1, T2, T3): AC1, AC2
2. `test(broadcast): look-alike areas are not reached and the stored area is the targeted one` (T4): AC3
3. `docs(bmad): complete Story 4.49`

### References

- [Source: epics.md#Story 4.49 (branch fix/thuan/sms-real-content-and-demo-phone, commit 291e3df)]
- [Source: _bmad-output/implementation-artifacts/4-4-backend-admin-broadcast-persistence-delivery.md: original broadcast story; review 2026-12-17 found the substring match]
- [Source: services/core-api/src/test/java/vn/terrawatch/core/controller/FlowTestBase.java: `seedArea`, `subscribe`, mocked `fcm`/`sms`]

## Dev Agent Record

### Agent Model Used

Claude Opus 5.5 (claude-opus-5-5)

### Debug Log References

- Full suite (fresh reports): 2005 run, 1 failure, 1 error, 7 skipped. Failure = `StaffValidationMatrixTest` row "areaId unknown 99999 … NO_RECIPIENTS 200", which asserted the old AC2-violating behaviour: changed to 404, plus a new "areaId missing → 400" row. Error = `AuthorizationMatrixTest` context load ("too many clients", known flake). Rerun of both alone: 229/229 and 266/266 pass.
- Two more tests asserted the old behaviour and were not listed in T3: `AlertSubscriptionLifecycleApiTest` (inactive area → now 404) and `PushAlertsApiTest.noRecipientsDoesNotCreateBroadcastRow` (unknown id 99999 → now 404; area 1 with no subscribers stays NO_RECIPIENTS).

### Completion Notes List

- Ultimate context engine analysis completed - comprehensive developer guide created
- `NotificationService`: `matchAreas` (exact + two-way substring name match) replaced by `activeArea(Integer)`: null → 400 "areaId is required", unknown/inactive → 404; `preview` reuses it. Recipients, audience and the stored `area_id` all come from that one area (AC1–AC3). `NO_RECIPIENTS` 200 kept for an active area with nobody to reach.
- `BroadcastAlertRequest`: `targetArea` removed (Jackson ignores it if an old client still sends it, then T1 answers 400).
- Tests: unit tests target by id; new unit tests for 400/404/nothing sent and "Sa Pa Town not pulled in"; two new real-DB tests in `BroadcastBoundaryApiTest` (look-alike area not reached + stored area_id; inactive area 404, no row).
- runId → area resolution not built (user decision 2026-12-18).

### File List

- services/core-api/src/main/java/vn/terrawatch/core/service/NotificationService.java
- services/core-api/src/main/java/vn/terrawatch/core/dto/BroadcastAlertRequest.java
- services/core-api/src/test/java/vn/terrawatch/core/service/NotificationServiceTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/AuthControllerTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/BroadcastBoundaryApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/AlertSubscriptionLifecycleApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/PushAlertsApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/validation/StaffValidationMatrixTest.java
- _bmad-output/implementation-artifacts/4-49-broadcast-exact-area-targeting.md
- _bmad-output/implementation-artifacts/sprint-status.yaml

## Change Log

- 2026-12-18: Story created (ready-for-dev).
- 2026-12-18: Implemented T1–T4; a broadcast targets exactly one active area by id. Status → review.
- 2026-12-18: Code review (BMAD + Ponytail): 1 patch applied (API spec no longer documents the targetArea name match), 1 deferred (QA test-condition rows), 3 dismissed. Status → done.
