---
baseline_commit: b83c2f251776721706cbf05d11436f78a5ce4d32
---

# Story 4.51: Gateway and migration hygiene

Status: done

<!-- Source: epics.md#Story 4.51 on branch fix/thuan/sms-real-content-and-demo-phone. AC1 was changed by the owner on 2026-12-18, see "Decision". -->

## Story

As the backend owner of TerraWatch,
I want the small infrastructure gaps found in review closed,
so that every migration path builds the same schema, the gateway's limits are explicit, an expired order is not shown as active, and a teammate with a local PostgreSQL can still run the stack.

## Acceptance Criteria

1. `services/core-api/src/main/resources/db/migration/` is the only migration folder: `scripts/migrate.py` and the GIS CI read it, and `database/migrations/` and `MigrationDirectoriesInSyncTest` are removed. (Replaces the original "the two folders match" wording.)
2. The gateway sets `client_max_body_size` large enough for a 700 KB photo in base64 JSON.
3. Preflight `OPTIONS` requests are rate-limited.
4. Broadcasts past `valid_until` read as `expired` wherever status is counted (admin history, KPI), not `active`.
5. The README explains how to run the stack when a local PostgreSQL already holds port 5432, using an override file that maps 5433.

## Decision (Thuận, 2026-12-18): one migration folder

V15 contains a real person's phone number. Copying V15 to `database/migrations/` would put the number in a second file. Editing V15 would change its Flyway checksum and stop core-api on every database that already ran it. Keeping only the Flyway folder avoids both and removes the cause of the drift.

The number stays in V15 and in git history. Story 4.45's V19 clears it from the data. Never print it in logs, commits or PR text.

## Tasks / Subtasks

- [x] **T1. One migration folder** (AC: 1)
  - [x] `scripts/migrate.py`: point `MIGRATIONS_DIR` at `services/core-api/src/main/resources/db/migration`. Update the path assertion in `services/gis-service/tests/test_script_migrate.py:65`.
  - [x] `.github/workflows/ci-gis-service.yml`: same change in both `paths` lists (V1–V3) and in the three `psql -f` lines.
  - [x] Delete `database/migrations/` and `MigrationDirectoriesInSyncTest.java`. Keep `database/init.sql`, `seed.sql` and `seed_v3_fixtures.sql`.
  - [x] Do not edit any file in the Flyway folder: checksums are recorded in existing databases.
  - [x] Update the current docs: `README.md:90`, `docs/BACKEND_DEVELOPMENT_AND_TESTING_GUIDE.md` (lines 4, 82, 146), `docs/TEST_PLAN_VI.md:597` (DATA-03), `scripts/create_github_issues.py:74`. Leave finished story files and `docs/test-cases/test-conditions.csv` alone: they record past work.
- [x] **T2. Explicit body limit** (AC: 2)
  - [x] `gateway/nginx.conf`, `server` block: `client_max_body_size 2m;`. A 700,000-byte photo is about 933,400 base64 characters, which only just fits nginx's implicit 1 MB. With 2 MB, a slightly oversized photo reaches core-api and gets its own 400 instead of nginx's 413.
  - [x] `ReportPhotoRequest` Javadoc: replace "under the gateway's 1 MB body limit" with the new value.
- [x] **T3. Rate-limit preflight** (AC: 3)
  - [x] Add a zone beside `api_limit`: `limit_req_zone $binary_remote_addr zone=preflight_limit:10m rate=50r/s;`. A separate zone keeps preflights from using up the budget of real requests.
  - [x] Replace `return 204;` in the server-level `if` with `rewrite ^ /__preflight last;` and add:
    ```nginx
    # "return" runs before limit_req, so the 204 has to come from try_files, which runs after it.
    location = /__preflight {
        internal;
        limit_req zone=preflight_limit burst=20 nodelay;
        try_files /nonexistent =204;
    }
    ```
  - [x] Do not just move `if (...) { return 204; }` into the locations: it would still answer before `limit_req`.
- [x] **T4. Expired broadcasts read as expired** (AC: 4)
  - [x] `BroadcastRepository.history`: select `CASE WHEN b.status = 'active' AND b.valid_until <= now() THEN 'expired' ELSE b.status END AS status`. A revoked order stays `revoked`; a NULL `valid_until` stays `active`. Update the `BroadcastHistoryItem` Javadoc (active, expired or revoked).
  - [x] `apps/webgis/src/api/broadcastHistory.js`: add `expired: b.status === 'expired'`. Keep the delivery label (`GỬI THẤT BẠI`, `GỬI MỘT PHẦN`, `ĐÃ GỬI`): whether it was delivered and whether it is still valid are different facts.
  - [x] `BroadcastHistoryModal.jsx`: show `HẾT HẠN` beside the delivery badge when `selectedEntry.expired` and the entry is not revoked.
  - [x] `kpis.js`: the card "Cảnh báo đã phát 24h" keeps counting everything sent. Append the number in force to its sub-label: `… thiết bị đã nhận · N còn hiệu lực`, where N excludes expired entries.
- [x] **T5. README** (AC: 5)
  - [x] After the service table, add a short note with this `docker-compose.override.yml`:
    ```yaml
    services:
      postgres:
        ports: !override
          - "127.0.0.1:5433:5432"
    ```
  - [x] Say that containers keep using `postgres:5432`, that tools on the host use `localhost:5433`, that `!override` needs Docker Compose 2.24 or newer, and that the file is personal and must not be committed.
- [x] **T6. Tests** (AC: 1–4)
  - [x] Run `scripts/migrate.py` and the GIS CI's V1–V3 `psql` steps against an empty throwaway database, never the shared development one.
  - [x] `BroadcastLifecycleApiTest.adminSeesTheOrderAndItsDeliveriesInEveryState`: the `expired` row now expects `expired`; correct the comment "expiry is not a stored status" to say that it is derived when read.
  - [x] `test-broadcast-history.mjs`: an expired row keeps its delivery label and has `expired: true`.
  - [x] `test-aoi-csv-kpi.mjs`: one expired entry is still counted as sent but not as in force.
  - [x] `gateway/check-routes.sh`: add one check that an `OPTIONS` request answers 204 and that a direct `GET /__preflight` does not.
  - [x] Verify live, recorded in the Debug Log: a burst of `OPTIONS` gets some 503 answers, a single one gets 204 with the CORS headers, and a 933,400-character photo body is not answered 413.

### Review Findings

- [x] [Review][Patch] Preflight burst (20) is lower than the GIS/tiles burst (30): from port 5173 a burst of 21–30 GIS calls that the gateway accepts now loses some preflights, so the browser blocks them. Use `burst=30` [gateway/nginx.conf:78]
- [x] [Review][Patch] After revoking an expired order the badge "HẾT HẠN" stays beside "ĐÃ THU HỒI" until reload; T4 asks to hide it for revoked orders [apps/webgis/src/components/BroadcastHistoryModal.jsx:378]
- [x] [Review][Patch] The admin history row does not document the `status` values active/expired/revoked [docs/API_SPECIFICATION.md:43]
- [x] [Review][Patch] The preflight item from Story 1.3 is fixed here but still listed as open [_bmad-output/implementation-artifacts/deferred-work.md:12]
- [x] [Review][Patch] Lean: let `check` accept any exact status code and replace the three copied curl blocks with one line each [gateway/check-routes.sh:6]
- [x] [Review][Patch] Lean: the Flyway path is already inside `services/core-api`, listed beside it [scripts/create_github_issues.py:74, docs/BACKEND_DEVELOPMENT_AND_TESTING_GUIDE.md:4]

## Dev Notes

### Current state

- [gateway/nginx.conf](gateway/nginx.conf): no `client_max_body_size`, so nginx's 1 MB default applies. Preflight is answered by a server-level `if ... return 204`, before any `limit_req`.
- [services/core-api/src/main/java/vn/terrawatch/core/repository/BroadcastRepository.java](services/core-api/src/main/java/vn/terrawatch/core/repository/BroadcastRepository.java): `history` returns the stored status, which is only ever `active` or `revoked`.
- [apps/webgis/src/utils/kpis.js](apps/webgis/src/utils/kpis.js): counts every non-revoked order sent in the last 24 hours. An order that cites a forecast can expire within those 24 hours.
- The two migration folders differ today: V15 is missing from `database/migrations/`, and its V3 has one extra comment line. `scripts/migrate.py` and the GIS CI are the only code that reads that folder.

### Already tried

The T3 configuration was run in a temporary `nginx:alpine` container (5 r/s, burst 5): one `OPTIONS` answered 204 with the server's `add_header` values, a direct `GET /__preflight` answered 404, and 40 quick requests gave 7 × 204 and 33 × 503. The gateway image is `nginx:1.25-alpine`, so repeat the check there.

### What must be preserved

- `BroadcastRepository.forUser` (`GET /api/v1/alerts/broadcasts`) keeps `status = active` plus the separate `expired` flag. The citizen page reads the flag, and `BroadcastBoundaryApiTest` pins this contract.
- `revoke` still works on an expired order: the stored status remains `active` (`anOrderThatAlreadyExpiredCanStillBeRevokedAndThenReadsRevoked`).
- `test-aoi-csv-kpi.mjs` expects the KPI sub-label to start with `7 thiết bị`, so append to it.

### Ponytail guardrails

- No scheduled job, stored status or migration for expiry: it is derived in the query.
- No new class, dependency or script.
- Changes stay in core-api, gateway, the migration script and its test, the GIS CI paths, docs and three small WebGIS files. No GIS service code changes. No cross-schema access is added.

### Out of scope

- CORS `*` together with credentials in the gateway.
- Removing the phone number from V15 or from git history.

### Overlap with open PRs

- 4.45 adds V19 to both folders. Whichever PR merges second must drop `database/migrations/V19__*.sql`; otherwise git recreates the folder without any conflict.
- The GIS CI and its test belong to the GIS owner: ask them to review that part.
- 4.49 does not change `BroadcastRepository`. It adds tests to `BroadcastBoundaryApiTest`, which this story leaves alone.
- All three open PRs edit `sprint-status.yaml`; keep every line when merging.
- The WebGIS part belongs to Huy's area: tell him before merging.

### Testing

- Core:
  `MSYS_NO_PATHCONV=1 docker run --rm --network container:terrawatch-postgis -v "$(pwd -W)":/repo -v terrawatch-m2:/root/.m2 -w /repo/services/core-api -e AUTH_TEST_DATABASE_URL=jdbc:postgresql://localhost:5432/auth_story_1_1_test maven:3.9-eclipse-temurin-17-alpine mvn -B -q test`
- `AuthorizationMatrixTest` can fail in the full run with "too many clients"; rerun it alone.
- WebGIS: `npm test` in `apps/webgis`.
- Gateway: the `nginx -t` command from `.github/workflows/ci-gateway.yml`, then `gateway/check-routes.sh`.

### Commit plan (ask before every git command, never `git add .`)

1. `chore(db): keep one migration folder` (T1)
2. `fix(gateway): explicit body limit and rate-limited preflight` (T2, T3)
3. `fix(broadcast): expired orders read as expired in history and KPI` (T4)
4. `docs(readme): run the stack when port 5432 is taken` (T5)
5. `docs(bmad): complete Story 4.51`

Tests go in the commit of the behaviour they cover.

### References

- [Source: epics.md#Story 4.51, branch fix/thuan/sms-real-content-and-demo-phone]
- [Source: _bmad-output/implementation-artifacts/deferred-work.md: unthrottled OPTIONS preflight]
- [Source: docs/TEST_PLAN_VI.md: DATA-03, migration folders differ]

## Dev Agent Record

### Agent Model Used

Claude Opus 5.5 (claude-opus-5-5)

### Debug Log References

- Red first: the `expired` history row in core-api and the web history test failed before the change.
- Gateway, `nginx:1.25-alpine` in a temporary container in front of the running core-api: `nginx -t` ok; one `OPTIONS` → 204 with the CORS headers; 200 quick `OPTIONS` → 26 × 204 and 174 × 503; a real request right after the burst → 401 from core-api, not 503; bodies of 933,400 and 1,200,000 characters → 401 from core-api (no token sent), 2,200,000 → 413. All `check-routes.sh` lines ok; GIS answered 502 because it was not running.
- Migrations, throwaway PostGIS container: `migrate.py` applied V1–V18 from the Flyway folder; the GIS CI's `psql` steps ran without error in a second empty database.
- `test_script_migrate.py`: 18 passed (run with `--noconftest`; `psycopg2` is not installed on the host).
- WebGIS: `npm test` passed; `vite build` passed in a scratch copy.
- Core-api full suite: 1999 run, 0 failures, 5 skipped, 1 error: `AuthorizationMatrixTest` could not open a connection ("too many clients", known flake); run alone it passes 266/266.
- After the review patches: 30 quick `OPTIONS` → 30 × 204; 200 more straight after → 8 × 204 and 192 × 503; all `check-routes.sh` lines ok, and it exits 1 when the gateway is down; WebGIS `npm test` and `vite build` passed. No Java file changed, so the core-api suite was not rerun.

### Completion Notes List

- `database/migrations/` and its sync test are gone; the script, the GIS CI and the docs use the Flyway folder. No file in that folder was changed.
- Expiry is derived in `BroadcastRepository.history`. The stored status, `revoke` and the citizen endpoint are unchanged.
- Not run: the rest of the GIS suite (no service code changed) and the Playwright e2e tests (the badge is covered only by the build and the mapping test).

### File List

- .github/workflows/ci-gis-service.yml (modified)
- README.md (modified)
- _bmad-output/implementation-artifacts/4-51-gateway-and-migration-hygiene.md (modified)
- _bmad-output/implementation-artifacts/sprint-status.yaml (modified)
- _bmad-output/implementation-artifacts/deferred-work.md (modified)
- apps/webgis/src/api/broadcastHistory.js (modified)
- apps/webgis/src/components/BroadcastHistoryModal.jsx (modified)
- apps/webgis/src/utils/kpis.js (modified)
- apps/webgis/tests/test-aoi-csv-kpi.mjs (modified)
- apps/webgis/tests/test-broadcast-history.mjs (modified)
- database/migrations/ (deleted, 17 files)
- docs/API_SPECIFICATION.md (modified)
- docs/BACKEND_DEVELOPMENT_AND_TESTING_GUIDE.md (modified)
- docs/TEST_PLAN_VI.md (modified)
- gateway/check-routes.sh (modified)
- gateway/nginx.conf (modified)
- scripts/create_github_issues.py (modified)
- scripts/migrate.py (modified)
- services/core-api/src/main/java/vn/terrawatch/core/dto/BroadcastHistoryItem.java (modified)
- services/core-api/src/main/java/vn/terrawatch/core/dto/ReportPhotoRequest.java (modified)
- services/core-api/src/main/java/vn/terrawatch/core/repository/BroadcastRepository.java (modified)
- services/core-api/src/test/java/vn/terrawatch/core/controller/BroadcastLifecycleApiTest.java (modified)
- services/core-api/src/test/java/vn/terrawatch/core/migration/MigrationDirectoriesInSyncTest.java (deleted)
- services/gis-service/tests/test_script_migrate.py (modified)

## Change Log

- 2026-12-18: Story created. The owner chose a single migration folder and AC1 was reworded to match.
- 2026-12-18: Implemented; status set to review.
- 2026-12-18: Code review: 6 patches applied, none deferred; status set to done.
