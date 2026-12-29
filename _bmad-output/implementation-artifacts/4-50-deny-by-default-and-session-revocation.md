---
baseline_commit: 3386797
---

# Story 4.50: Deny-by-default security and session revocation

Status: done

<!-- Source: _bmad-output/planning-artifacts/members/thuan-backend/epics.md#Story 4.50. Branch fix/thuan/deny-by-default-and-session-revocation from origin/main eabc883. -->

## Story

As the TerraWatch operator,
I want every new core-api endpoint to be private unless it is declared public, and a changed password to end every older session,
so that a forgotten security rule never exposes data, and a stolen token stops working once the owner changes or resets the password.

## Acceptance Criteria

1. **Deny by default.** The blanket `.requestMatchers("/api/v1/**").permitAll()` in `SecurityConfig` is removed. Only an explicit public list is open:
   - the auth entry points that are already public (register, login, google, officer-requests, email-exists, password-reset/*, phone-otp/*);
   - API docs (`/api-docs/**`, `/swagger-ui/**`, `/swagger-ui.html`) and `/error`;
   - the public map reads: `GET /api/v1/monitoring-areas`, `GET /api/v1/landslides/active`, `GET /api/v1/landslides/geofence`, `GET /api/v1/landslides/offline-sync`.

   Any other request without a valid token gets 401, including a path that is not mapped at all. The existing web and mobile flows keep working: `AuthorizationMatrixTest`, the web e2e suite and `gateway/check-routes.sh` all pass.
2. **CORS from the environment.**
   - The browser only gets `Access-Control-Allow-Origin` for an origin listed in `CORS_ALLOWED_ORIGINS` (comma-separated). It never gets `*`.
   - `Access-Control-Allow-Credentials` is no longer sent. Clients send the token in the `Authorization` header, never in a cookie.
   - The gateway answers with `Vary: Origin`.
   - This holds in the gateway, the only public entry point, and in core-api's own Spring CORS config.
3. **Session revocation.**
   - A successful password change (`PUT /api/v1/auth/password`), phone reset (`POST /api/v1/auth/password-reset`) or email reset (`POST /api/v1/auth/password-reset/email/complete`) sets `core_schema.users.password_changed_at`.
   - A token whose `iat` is earlier than that time, compared at whole seconds, is refused with 401.
   - `PUT /api/v1/auth/password` returns 200 with a fresh `AuthResponse`, so the device that made the change stays signed in.
   - Accounts that never changed their password (`password_changed_at` NULL) keep all their tokens.
4. **Stricter rate limit on sign-in and reset.**
   - At the gateway, `POST /api/v1/auth/login` and every `/api/v1/auth/password-reset*` path share their own per-IP zone. It is stricter than `api_limit`: 10 requests per minute with a burst of 10.
   - Requests over the limit get **429** with JSON `{"message":"Bạn thử quá nhiều lần. Vui lòng đợi một phút rồi thử lại."}`.
   - The `/api/v1/core/...` alias cannot be used to skip this zone.

## Tasks / Subtasks

- [x] **T1: Deny by default (AC1)** in `services/core-api/src/main/java/vn/terrawatch/core/config/SecurityConfig.java`
  - [x] Replace `.requestMatchers("/api/v1/**").permitAll()` with `.requestMatchers(HttpMethod.GET, "/api/v1/monitoring-areas", "/api/v1/landslides/active", "/api/v1/landslides/geofence", "/api/v1/landslides/offline-sync").permitAll()`. Keep `.anyRequest().authenticated()` as the last rule.
  - [x] Delete the comment that says other routes "stay permitAll below". Leave every other rule as it is.
  - [x] In `AuthorizationMatrixTest`, fix the class Javadoc, which still says "SecurityConfig ends with permitAll()". Add one test: an anonymous `GET /api/v1/does-not-exist` gets 401.
- [x] **T2: CORS from env (AC2)**
  - [x] Core:
    - `corsConfigurationSource()` reads `@Value("${cors.allowed-origins}") List<String>` and calls `setAllowedOrigins(origins)`. It drops `setAllowedOriginPatterns("*")` and `setAllowCredentials(true)`.
    - Add `cors.allowed-origins: ${CORS_ALLOWED_ORIGINS:http://localhost:5173,http://localhost:8080}` to `application.yml`.
    - Turn the bean method into a parameterised `@Bean`. Do not add a properties class.
  - [x] Gateway, `gateway/nginx.conf`, in the `http` block:
    - Add `map $http_origin $cors_origin { default ""; include /etc/nginx/cors-origins.map; }`.
    - In `server`, replace the `'*'` ACAO line with `add_header 'Access-Control-Allow-Origin' $cors_origin always;`. nginx does not send a header whose value is empty.
    - Add `add_header 'Vary' 'Origin' always;` and delete the `Access-Control-Allow-Credentials` add_header.
    - Keep `proxy_hide_header` for both headers, so the upstreams' own `*` never reaches the browser.
  - [x] Gateway, new `gateway/cors-origins.sh`, copied into `/docker-entrypoint.d/` by the `Dockerfile`:
    - It writes one map line per origin: `"<origin>" "<origin>";`.
    - The official nginx image runs `/docker-entrypoint.d/*.sh` before nginx starts.
    - When `CORS_ALLOWED_ORIGINS` is empty, it writes an empty file, so no origin is allowed.
  - [x] Compose and env: add `CORS_ALLOWED_ORIGINS: ${CORS_ALLOWED_ORIGINS:-http://localhost:5173,http://localhost:8080}` to **both** `core-api` and `gateway` in `docker-compose.yml`. Add it with a one-line comment to `.env.example`.
  - [x] Test: in a MockMvc test, an `OPTIONS` preflight from a listed origin returns that origin and no `Access-Control-Allow-Credentials`; one from an unlisted origin gets no ACAO. Add these to the T1 test class or the existing security test, not a new class with new setup.
- [x] **T3: Session revocation (AC3)**
  - [x] Add `V21__password_changed_at.sql` with `ALTER TABLE core_schema.users ADD COLUMN password_changed_at TIMESTAMPTZ;`. It is nullable with no backfill, so existing sessions stay valid.
  - [x] `User.java`: add the field `passwordChangedAt` (`OffsetDateTime`, `@Column(name = "password_changed_at")`) with its getter and setter.
  - [x] Set `user.setPasswordChangedAt(OffsetDateTime.now())` next to each of the 3 `setPasswordHash` calls: `AuthService.changePassword`, `AuthService.resetPassword` and `EmailResetService.complete`. Update the `resetPassword` Javadoc, which says "Existing tokens stay valid until they expire".
  - [x] `JwtAuthenticationFilter`: the user is already loaded. Add one condition to the existing refusal `if`: `user.getPasswordChangedAt() != null && (claims.getIssuedAt() == null || claims.getIssuedAt().toInstant().isBefore(user.getPasswordChangedAt().toInstant().truncatedTo(ChronoUnit.SECONDS)))`. `iat` has whole seconds only; without the truncation, the fresh token returned by `PUT /auth/password` would be refused.
  - [x] Change `AuthService.changePassword` to return `response(user)`. Change `AuthController.changePassword` to return the `AuthResponse` with 200, removing `@ResponseStatus(NO_CONTENT)`.
  - [x] Tests in an existing flow test class (`FlowTestBase` helpers), using the sign-in helper that exists there:
    - (a) change the password: the old token gets 401 on `GET /auth/me`, and the returned token gets 200;
    - (b) a phone reset kills the old token;
    - (c) an email reset kills the old token;
    - (d) a user with `password_changed_at` NULL keeps working.
- [x] **T4: Strict auth rate limit (AC4)** in `gateway/nginx.conf`
  - [x] Add `limit_req_zone $binary_remote_addr zone=auth_strict:10m rate=10r/m;` next to `api_limit`.
  - [x] Add `location = /api/v1/auth/login` and `location /api/v1/auth/password-reset`. Each has `limit_req zone=auth_strict burst=10 nodelay; limit_req_status 429;` and the same `proxy_pass` and headers as `/api/v1/auth/`. Use `proxy_pass http://core_api_upstream;` with no URI part, so the path is passed through unchanged.
  - [x] JSON body for 429: `error_page 429 = @too_many;` and `location @too_many { default_type application/json; return 429 '{"message":"..."}'; }`. Check that the CORS headers set in `server` are still on this answer, because without them the browser hides the message.
  - [x] Close the bypass: change the alias regex to `location ~ ^/api/v1/core/(?!auth/)(.*)$`. No client calls `/api/v1/core/auth/...`; checked with grep on `apps/`.
  - [x] Update the outdated comment on `location /api/v1/auth/`, which says "no auth-specific throttling was found to be needed".
  - [x] Add to `gateway/check-routes.sh`:
    - `check GET /api/v1/core/auth/me` must not reach core-api: expect 200 HTML from the SPA, or a 404.
    - A loop of 21 `POST /api/v1/auth/login` calls must end with 429.
    - An `OPTIONS` request with an unlisted `Origin` must have no ACAO header.
- [x] **T5: Clients read the 429 message**
  - [x] Web:
    - `LoginPage.jsx` already shows `err.response.data.message` for codes other than 401, so it needs no change. Confirm it in the e2e suite with one route-mocked 429 case in `loginpage.spec.js`.
    - Add `429` to the status list that returns the server's message in `resetErrorMessage` (`registerError.js`) and in `authApi.resetPassword`.
  - [x] Mobile (Quân): no change. A 401 after a password change on another device already shows "Hết phiên đăng nhập". Note in the PR that `changePassword` may now save the returned token.
- [x] **T6: Docs and checks**
  - [x] `docs/API_SPECIFICATION.md`: deny by default with the public list, `PUT /auth/password` returning 200 `AuthResponse`, 401 after a password change, 429 on sign-in and reset, and `CORS_ALLOWED_ORIGINS`.
  - [x] Run the core suite (AuthorizationMatrixTest alone too), `npm test`, build and Playwright in a scratch copy, and `gateway/check-routes.sh` against a gateway started on a test stack.

### Review Findings

- [x] [Review][Patch] The site's own public origin must be in `CORS_ALLOWED_ORIGINS`, or core-api answers 403 "Invalid CORS request" to every same-site POST: the browser sends `Origin` on POST, and core sees `Host` without the public port or scheme, so it treats the request as cross-origin. Say so in the `.env.example` comment and the PR [.env.example:24]
- [x] [Review][Patch] `CORS_ALLOWED_ORIGINS=*` would be expanded by the shell to file names; add `set -f` [gateway/cors-origins.sh:4]
- [x] [Review][Patch] Lean: the two identical `auth_strict` blocks can be one `location ~ ^/api/v1/auth/(login$|password-reset)` (-9 lines) [gateway/nginx.conf:141-159]

## Dev Notes

### Current state (read on eabc883)

- **`SecurityConfig.java`:**
  - Explicit rules come first, then `/api/v1/**` `permitAll`, then `anyRequest().authenticated()`. Anything under `/api/v1` with no rule of its own is therefore public.
  - With the controllers on `main`, the only routes that depend on the blanket rule are the 4 public map GETs and `PATCH /api/v1/community-reports/{id}/status`. That PATCH has `@PreAuthorize("hasAnyRole('OFFICER','ADMIN')")`; after T1 an anonymous call gets 401 instead of 403, which is correct.
  - CORS: `setAllowedOriginPatterns("*")` together with `setAllowCredentials(true)`.
- **Gateway (`gateway/nginx.conf`):**
  - At `server` level it sends `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. It hides the upstreams' own ACAO and ACAC; Story 1.3 had found that two ACAO values were sent.
  - Preflights are answered with a 204 at `/__preflight` (Story 4.51).
  - All auth routes use `api_limit` (50 r/s, burst 20).
  - With no `limit_req_status`, nginx answers 503 when the limit is hit.
- **gis-service and ai-service** also use FastAPI `CORSMiddleware(allow_origins=["*"], allow_credentials=True)`. Their headers never reach a browser: the gateway hides them, ai has no public route, and gis is reached only through the gateway. These services are not owned by core, so they are out of scope (see Out of scope).
- **`JwtAuthenticationFilter`:**
  - It already reloads the user by `sub` on every request and refuses locked, unapproved or deleted accounts (Story 4.7). Revocation is therefore one more condition in that `if`: no extra query, no new table and no token blacklist.
  - Any `JwtException` clears the context, so the entry point answers 401.
- **`JwtTokenProvider.generateToken`** sets `iat` (`issuedAt`) with seconds precision.
- **Where the password hash is written:** `AuthService.java:137` (`resetPassword`), `AuthService.java:235` (`changePassword`) and `EmailResetService.java:99` (`complete`). The V4 seed does not count. No other place, checked with grep.
- **Clients:**
  - The web has no change-password screen.
  - Mobile `auth_repository.dart:155 changePassword` returns `Future<void>` and ignores the body. A 200 with a body therefore does not break it, but until Quân saves the new token the phone is signed out on its next call.
  - The web sends the token in the `Authorization` header and never uses `withCredentials` (`liveUpdates.js` uses `fetch` with a header). Dropping ACAC breaks nothing.
  - The web dev server (5173) calls the gateway on 8080, so `http://localhost:5173` must be in the default list.
- **`AuthorizationMatrixTest`** already lists exactly the 16 public routes (12 auth and 4 map GETs) as `PUBLIC`. Its `routeTableMatchesMappedRoutes()` fails when a route is mapped but missing from the table. After T1 it is the main proof of AC1.

### What must be preserved

- Every rule already in `SecurityConfig`: the ASYNC dispatch `permitAll` (Story 4.35 stream), the role rules and `/error`.
- Preflight 204 handling and the `__preflight` internal-only check from Story 4.51.
- The single ACAO header: keep `proxy_hide_header` in `server`, not per location.
- Login timing protection: `dummyHash` in `AuthService.login`.
- Wrong current password on `PUT /auth/password` stays **400**, not 401, so clients do not sign the user out.

### Merge order and migration number

- V20 is taken by Story 4.48, which is not merged yet. This story uses **V21**.
- Flyway refuses to start when a lower version (V20) arrives after V21 has been applied. **The merge order must be 4.46 → 4.48 → 4.50**, or V21 must be renamed before merging if 4.50 is ready first. Say this in the PR.
- `sprint-status.yaml`: 4.46 and 4.48 add their keys on their own branches. Expect a small conflict on the `# last_updated` line and solve it by hand.

### Ponytail guardrails

- No token blacklist, Redis store, refresh tokens or `token_version` counter. One timestamp column compared with `iat` is enough.
- No `CorsProperties` class or `SecurityProperties` holder: use one `@Value` list.
- No custom rate-limit filter in Spring (bucket4j, Redis counters). nginx `limit_req` already exists.
- No envsubst template engine for the whole `nginx.conf`. A 3-line entrypoint script writes one map file.
- No new public-path constant class. The list stays inline in `SecurityConfig`, as today.

### Out of scope

- CORS in gis-service and ai-service (FastAPI): it does not reach a browser through the gateway. List it in `deferred-work.md` for the service owners.
- Rate limits on `phone-otp/request`, `google` and `register`. `PhoneOtpService` already caps attempts. Only login and reset are in the AC.
- Signing out other devices after an admin locks an account. Story 4.7 already handles this through `isActive`.
- Mobile code (Quân) and `apps/webgis` beyond the 429 message.

### Risks to state in the PR

- **CGNAT:** many phones on one carrier IP share the 10/min login budget. During a real emergency a crowd behind one IP could be throttled. The values are easy to raise later in `nginx.conf`.
- `$binary_remote_addr` is the client's IP only while the gateway is the first hop. Behind another proxy, every user shares one bucket.
- Every token issued before a password change dies at once, including the user's other devices. This is intended.
- `/auth/password-reset/check` in the web swallows every error and returns `false`. When it is rate-limited, it says "not eligible" instead of "wait". This is minor and noted for Huy.

### Testing

- **Core:** use the helper `mvnt.sh` in the scratchpad (with the test DB `auth_story_1_1_test`), one Maven run at a time. `AuthorizationMatrixTest` may fail in the full run with "too many clients"; run it alone.
- **Web:** `npm test`, then build and run Playwright in a scratch copy (`loginpage.spec.js`, `forgotpassword.spec.js`, `auth.spec.js` plus the usual set). The e2e suite mocks the API, so it proves the client side only. `AuthorizationMatrixTest` and `check-routes.sh` prove the server side.
- **Gateway:** check with `nginx -t` in the built image. Run `check-routes.sh` only against a throwaway stack, never against the user's live `.env`, which may send real SMS.

### Commit plan (ask before every git command, never `git add .`)

1. `feat(db): users carry password_changed_at (V21)`
2. `feat(core): deny by default, public list is explicit` (T1)
3. `feat(core): a password change ends older sessions` (T3)
4. `feat(gateway,core): CORS origins come from the environment` (T2)
5. `feat(gateway): stricter limit on sign-in and reset` (T4 and the T5 web lines)
6. `docs: story 4.50 in review, API spec`

### References

- `_bmad-output/planning-artifacts/members/thuan-backend/epics.md` (Story 4.50)
- `services/core-api/src/main/java/vn/terrawatch/core/config/SecurityConfig.java`
- `services/core-api/src/main/java/vn/terrawatch/core/security/JwtAuthenticationFilter.java`, `JwtTokenProvider.java`
- `services/core-api/src/main/java/vn/terrawatch/core/service/AuthService.java`, `EmailResetService.java`
- `services/core-api/src/test/java/vn/terrawatch/core/security/AuthorizationMatrixTest.java`
- `gateway/nginx.conf`, `gateway/Dockerfile`, `gateway/check-routes.sh`
- Stories 1.3 (gateway CORS), 4.7 (filter reloads user), 4.51 (preflight)

## Dev Agent Record

### Agent Model Used

Claude Opus 5.5 (claude-opus-5-5)

### Debug Log References

- RED: the 5 new tests in `SessionRevocationApiTest` and `AuthorizationMatrixTest.unmappedPathNeedsAToken` failed for the expected reasons: 204 instead of 200, ACAC present, old tokens still 200, missing column, 404 instead of 401.
- The shared test DB `auth_story_1_1_test` already has V20 from the 4.48 branch. With V21 present, Flyway refuses it ("applied migration not resolved locally: 20"). This is the same risk as the merge order in Dev Notes. Tests ran on a separate DB, `auth_story_4_50_test`, created from `template_postgis`.
- `.cors(c -> c.configurationSource(cors))` with an injected `CorsConfigurationSource` failed, because Spring has two such beans (`mvcHandlerMappingIntrospector`). It now uses `.cors(Customizer.withDefaults())`, which picks the bean named `corsConfigurationSource`.
- Reverse check: removing `truncatedTo(SECONDS)` from the filter makes `changingThePasswordEndsOlderTokensAndReturnsAFreshOne` fail, because the fresh token gets 401. The code was restored and the restore checked.
- Gateway: built the image and ran it on a throwaway network with a Python stub that answers as core-api, ai-service, gis-service and webgis. Results:
  - `nginx -t` passes.
  - The map file holds one line per origin.
  - A listed origin gets its own ACAO and `Vary: Origin`; an unlisted origin gets no ACAO. The stub's own `*` and ACAC are hidden.
  - `/api/v1/core/landslides/active` still reaches core as `/api/v1/landslides/active`. `/api/v1/core/auth/me` reaches the SPA, not core.
  - 21 logins: 10 × 200, then 429 with the JSON message and the ACAO of the listed origin. `password-reset/email/request` shares the zone (429), and `register` is not limited (200).
  - With `CORS_ALLOWED_ORIGINS` unset, the map is empty, nginx starts, and no ACAO is sent.
  - The test containers, network and image were removed.

### Completion Notes List

- Ultimate context engine analysis completed - comprehensive developer guide created
- AC1:
  - `SecurityConfig` ends with the 4 public map GETs, then `anyRequest().authenticated()`. The blanket `/api/v1/**` permitAll is gone.
  - `AuthorizationMatrixTest`, which lists every mapped route by tier, passes, and a new test checks that an unmapped path gets 401.
- AC2:
  - Core uses `setAllowedOrigins` from `cors.allowed-origins` (`CORS_ALLOWED_ORIGINS`), without credentials.
  - The gateway uses a `map` filled by `/docker-entrypoint.d/40-cors-origins.sh`, sends `Vary: Origin`, and no longer sends ACAC.
  - The variable is in compose for both services and in `.env.example`.
- AC3:
  - V21 adds `users.password_changed_at`. It is set by change password, phone reset and email reset.
  - The filter refuses a token whose `iat` is before that time, at whole seconds.
  - `PUT /auth/password` returns 200 with a fresh `AuthResponse`. The 4 revocation tests pass, including the case where the column is NULL.
- AC4: a separate `auth_strict` zone at 10 r/m with burst 10 covers `= /api/v1/auth/login` and `/api/v1/auth/password-reset*`. It answers 429 with a Vietnamese JSON message, and the `/core/` alias excludes `auth/`.
- Web: `resetErrorMessage` and `authApi.resetPassword` show the 429 message. `LoginPage` already showed it; a new Playwright case covers this.
- Tests:
  - Core full run on `auth_story_4_50_test`: 2009 tests, 0 failures, 1 error (`AuthorizationMatrixTest`, the known "too many clients"). The same class passed alone, in the 652-test auth group.
  - Web: `npm test` 29 groups pass. Build passes. Playwright passed 66/66 for login, forgot-password, register, phone OTP, citizen, navbar and dialogs. Full suite: 212/216 passed. The 4 failures are all in `auth.spec.js`, which signs in against a real gateway on `localhost:8080`; none was running (`/health` did not answer), so they fail the same way without this change. Every mocked spec passed.
- `gateway/check-routes.sh` passed 14/14 against the built gateway on the stub stack. The stub answers 401 for `/api/v1/admin/*` and `/api/v1/auth/me`, as core does, so the `/core/auth/me` check would catch a leak. Not yet run against the real full stack: the user's `.env` may send real SMS.
- Out of scope, listed in `deferred-work.md`: CORS in gis and ai, `canResetPassword` hiding a 429, and mobile saving the new token.

### File List

- services/core-api/src/main/resources/db/migration/V21__password_changed_at.sql (new)
- services/core-api/src/main/resources/application.yml
- services/core-api/src/main/java/vn/terrawatch/core/config/SecurityConfig.java
- services/core-api/src/main/java/vn/terrawatch/core/entity/User.java
- services/core-api/src/main/java/vn/terrawatch/core/security/JwtAuthenticationFilter.java
- services/core-api/src/main/java/vn/terrawatch/core/service/AuthService.java
- services/core-api/src/main/java/vn/terrawatch/core/service/EmailResetService.java
- services/core-api/src/main/java/vn/terrawatch/core/controller/AuthController.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/SessionRevocationApiTest.java (new)
- services/core-api/src/test/java/vn/terrawatch/core/security/AuthorizationMatrixTest.java
- services/core-api/src/test/java/vn/terrawatch/core/controller/ProfileAndSubscriptionApiTest.java
- services/core-api/src/test/java/vn/terrawatch/core/validation/CitizenValidationMatrixTest.java
- gateway/nginx.conf
- gateway/Dockerfile
- gateway/cors-origins.sh (new)
- gateway/check-routes.sh
- docker-compose.yml
- .env.example
- apps/webgis/src/api/registerError.js
- apps/webgis/src/api/authApi.js
- apps/webgis/tests/test-register-errors.mjs
- apps/webgis/e2e/loginpage.spec.js
- docs/API_SPECIFICATION.md
- _bmad-output/implementation-artifacts/deferred-work.md
- _bmad-output/implementation-artifacts/sprint-status.yaml
- _bmad-output/implementation-artifacts/4-50-deny-by-default-and-session-revocation.md

## Change Log

- 2026-12-29: Story created (ready-for-dev).
- 2026-12-29: Implemented AC1-AC4 (deny by default, CORS from env, session revocation with V21, strict sign-in/reset limit); status review.
- 2026-12-29: Code review: 3 patches applied (CORS deploy note, `set -f`, one `auth_strict` location); gateway re-checked on the stub stack; status done.
