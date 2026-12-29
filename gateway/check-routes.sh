#!/bin/sh
# Story 1.3: public routes must not expose internal mutation endpoints. Usage: gateway/check-routes.sh [base-url]
# Needs the stack running (docker compose up). "open" means any status but 403.
G=${1:-http://localhost:8080}; fail=0
check() { # method path expect(status code|open)
  code=$(curl -s -o /dev/null -w '%{http_code}' -X "$1" "$G$2")
  if [ "$3" = "$code" ] || { [ "$3" = open ] && [ "$code" != 403 ]; }; then r=ok; else r=FAIL; fail=1; fi
  printf '%-4s %-7s %-40s %s\n' "$r" "$1" "$2" "$code"
}
for p in rainfall/ingest terrain/extract snapshots/create tiling; do check POST "/api/v1/gis/$p" 403; done
check POST /api/v1/ai/inference 403
check POST /api/v1/ai/forecasts 403
check GET  /api/v1/gis/rainfall/live open
check POST /api/v1/auth/login open
# Story 4.7: /admin must reach core-api (401 without a token), not the SPA (200 HTML / 405).
check GET /api/v1/admin/users 401
# Story 4.51: preflight is answered by the gateway; its internal location must not be reachable directly.
check OPTIONS /api/v1/auth/login 204
check GET /__preflight 404
# Story 4.50: the /core/ alias must not reach core-api's auth routes (that would skip the auth_strict limit).
code=$(curl -s -o /dev/null -w '%{http_code}' "$G/api/v1/core/auth/me")
if [ "$code" = 401 ]; then echo "FAIL GET     /api/v1/core/auth/me reached core-api ($code)"; fail=1; else echo "ok   GET     /api/v1/core/auth/me $code (not core-api)"; fi
# Story 4.50: only listed origins get Access-Control-Allow-Origin.
if curl -s -D - -o /dev/null -X OPTIONS -H 'Origin: https://not-listed.example' "$G/api/v1/auth/login" | grep -qi '^access-control-allow-origin'; then
  echo "FAIL OPTIONS  unlisted origin got Access-Control-Allow-Origin"; fail=1; else echo "ok   OPTIONS  unlisted origin gets no Access-Control-Allow-Origin"; fi
# Story 4.50: sign-in is limited to 10/min per IP with a burst of 10, so 21 quick tries end in 429. Run this last:
# it uses up this IP's sign-in budget for about a minute.
for i in $(seq 21); do code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{}' "$G/api/v1/auth/login"); done
if [ "$code" = 429 ]; then echo "ok   POST    /api/v1/auth/login x21 429"; else echo "FAIL POST    /api/v1/auth/login x21 $code"; fail=1; fi
exit $fail
