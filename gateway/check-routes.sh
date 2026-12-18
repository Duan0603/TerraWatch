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
exit $fail
