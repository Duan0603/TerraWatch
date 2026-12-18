#!/bin/sh
# Story 1.3: public routes must not expose internal mutation endpoints. Usage: gateway/check-routes.sh [base-url]
# Needs the stack running (docker compose up). Expect every BLOCKED line to be 403 and every OPEN line not to be.
G=${1:-http://localhost:8080}; fail=0
check() { # method path expect(403|open)
  code=$(curl -s -o /dev/null -w '%{http_code}' -X "$1" "$G$2")
  if { [ "$3" = 403 ] && [ "$code" = 403 ]; } || { [ "$3" = open ] && [ "$code" != 403 ]; }; then r=ok; else r=FAIL; fail=1; fi
  printf '%-4s %-6s %-40s %s\n' "$r" "$1" "$2" "$code"
}
for p in rainfall/ingest terrain/extract snapshots/create tiling; do check POST "/api/v1/gis/$p" 403; done
check POST /api/v1/ai/inference 403
check POST /api/v1/ai/forecasts 403
check GET  /api/v1/gis/rainfall/live open
check POST /api/v1/auth/login open
# Story 4.7: /admin must reach core-api (401 without a token), not the SPA (200 HTML / 405).
code=$(curl -s -o /dev/null -w '%{http_code}' "$G/api/v1/admin/users")
[ "$code" = 401 ] && echo "ok   GET    /api/v1/admin/users (no token)          $code" || { echo "FAIL GET    /api/v1/admin/users (no token)          $code (expected 401)"; fail=1; }
# Story 4.51: preflight is answered by the gateway; its internal location must not be reachable directly.
code=$(curl -s -o /dev/null -w '%{http_code}' -X OPTIONS "$G/api/v1/auth/login")
[ "$code" = 204 ] && echo "ok   OPTIONS /api/v1/auth/login                    $code" || { echo "FAIL OPTIONS /api/v1/auth/login                    $code (expected 204)"; fail=1; }
code=$(curl -s -o /dev/null -w '%{http_code}' "$G/__preflight")
[ "$code" = 404 ] && echo "ok   GET    /__preflight                           $code" || { echo "FAIL GET    /__preflight                           $code (expected 404)"; fail=1; }
exit $fail
