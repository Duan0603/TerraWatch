# Deferred Work Register

## Deferred from: code review of story-2.2 (2026-10-14)
- [x] [Review][Defer] Unify database connection factory between RainfallRepository and TerrainRepository [`services/gis-service/app/pipeline/terrain_repository.py:16`] — deferred, pre-existing pattern differences across repository classes.

## Deferred from: code review of story-1.1 (2026-10-15)
- [x] [Review][Defer] `.env.example`/root `.env` ship a real, non-placeholder `JWT_SECRET` default meant to be copied verbatim [`services/core-api/.env.example:21`, `.env.example:22`] — pre-existing file (commit `4af1cfb`), not touched by this diff, but now load-bearing since this story makes JWT signing live for the first time. `.env` itself is gitignored, so nothing live is committed — risk is a deployer never rotating the copied default.
- [x] [Review][Defer] Stateless JWT has no revocation/blacklist/refresh mechanism — inherent to the stateless-JWT architecture this story was scoped to deliver; a demoted/banned user's token stays valid up to `JWT_EXPIRATION_MS` (24h default). Would need a dedicated token-revocation story.
- [x] [Review][Defer] CORS allows `allowCredentials(true)` with `allowedOriginPatterns(List.of("*"))` [`services/core-api/src/main/java/vn/terrawatch/core/config/SecurityConfig.java` — `corsConfigurationSource()`] — pre-existing and untouched by this diff, now more consequential since a real bearer token exists to steal.

## Deferred from: code review of story-1.3 (2026-10-15)
- [x] [Review][Defer] Server-level `if ($request_method = 'OPTIONS') { return 204; }` [`gateway/nginx.conf`] runs before any location's `limit_req` applies — OPTIONS preflights are completely unthrottled. Pre-existing, predates this story's diff. **Resolved in Story 4.51.**
- [x] [Review][Defer] All `/api/v1/*` locations share one `limit_req_zone` bucket keyed only on client IP — heavy traffic to one location can 503 an unrelated location's request even though that location's own burst was never approached. Pre-existing zone definition and sharing pattern.
- [x] [Review][Defer] Trailing-slash-less prefix locations (`monitoring-areas`, `community-reports`, `notifications`, `diagnostic`, `landslides`) match by raw string prefix, not path segment — e.g. a hypothetical `/api/v1/notificationsFoo` would be wrongly captured. Pre-existing pattern (already true of `/api/v1/landslides`); no real route collides with this today.
- [x] [Review][Defer] New `location ~ ^/api/v1/core/(.*)$` regex alias [`gateway/nginx.conf`]: doesn't match bare `/api/v1/core` (no trailing slash, falls to SPA fallback); matches against nginx's decoded `$uri` so an encoded `%2F` could reshape `$1` unexpectedly; doesn't normalize a double slash before `proxy_pass`. Low-practical-risk nginx-mechanics edge cases against a Spring Boot backend, not reachable by any real client path today.
- [x] [Review][Defer] `/api/v1/tiles/0/0/0.pbf` has no matching GIS handler (gis-service only implements `/api/v1/gis/mvt/{z}/{x}/{y}.pbf`) — pre-existing backend gap, already observed and documented by Story 1.3's own dev agent as explicitly out of that story's scope.

## Deferred from: code review of story-2.4 (2026-12-18)
- [x] [Review][Defer] No per-user limit on report photo uploads, and photos never attached to a report are not cleaned up [`services/core-api/src/main/java/vn/terrawatch/core/service/FieldReportService.java` — `uploadPhoto`] — pre-existing
- [x] [Review][Defer] `GET /api/v1/community-reports` returns every report without paging [`services/core-api/src/main/java/vn/terrawatch/core/repository/SpatialRepository.java` — `listCommunityReports`] — pre-existing
- [x] [Review][Defer] Event deduplication and the negative/ambiguous-event sampling policy required by epics.md Story 2.4 have no sprint entry — owners Tú and Duẫn; candidate place: Story 3.1
## Deferred from: code review of 4-45-sms-honest-content-and-demo-phone (2026-12-17)

- `smsBody`, `stripDiacritics` and `normalizeE164` live in `TwilioSmsSender` but are used for every provider (`NotificationService`, `SmsGateSender`). Move them when Story 4.46 reworks the SMS wording.
- `TwilioSmsSender.smsBody` upper-cases the risk level without `Locale.ROOT`. Story 4.46 replaces the risk wording anyway.
- `ESMS_SANDBOX` defaults to `0` (live) in `application.yml` but `1` in `docker-compose.yml`, so running the jar outside Docker with eSMS keys sends real, charged SMS.
- The demo citizen's former personal number is still in `V15__multi_phase_sms_broadcast.sql` (an applied migration, immutable) and in git history. Removing it needs a history rewrite, which is a team decision.
## Deferred from: code review of 4-47-forecast-job-execution-correctness (2026-12-18)

- The try/catch around both `events.publishEvent` calls in `ForecastJobService` is dead code: `EventPublisher.publishEvent` already catches every exception. Removing it also means dropping the unit tests that mock a throwing publisher.
- `ForecastJobService.executeJob` saves the result by merging the whole detached entity; a change made to the row during the AI call (e.g. deactivation) is overwritten. There is no `@Version` on `ForecastRun`.
- `ForecastJobService.executeJob` logs `Job … COMPLETED` even when the run ended `UNAVAILABLE`.
## Deferred from: code review of 4-49-broadcast-exact-area-targeting (2026-12-18)

- `docs/test-cases/test-conditions.csv` rows IV-BRD-015/016/017 test input on `BroadcastAlertRequest.targetArea`, removed by Story 4.49; the QA catalogue should mark them obsolete or retarget them at `areaId`.
## Deferred from: code review of 4-46-broadcast-sms-matches-admin-intent (2026-12-19)

- `apps/mobile/lib/features/alerts/presentation/emergency_alert_screen.dart` labels every level except extreme as "CAO (HIGH)" on a red emergency screen. Since Story 4.46 the web can send low and medium, so residents would see a wrong level. Owner: Quân.
- `docs/test-cases/test-conditions.csv` row AC-BRD-005 still says `incidentPhase` defaults to `during_incident`; it is required since Story 4.46. Owner: QA.
## Deferred from: code review of 4-48-broadcast-async-delivery-and-resend (2026-12-19)

- `BroadcastRepository.smsRecipients` is distinct per user and number, so two accounts with the same phone number (a shared family phone) get the same paid SMS twice. Sending once per number needs a decision first: an SMS-only user sees the order in the inbox only through their own delivery row, and the preview counts users.
