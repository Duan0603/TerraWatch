#!/bin/sh
# Story 4.50: one nginx map line per allowed browser origin (CORS_ALLOWED_ORIGINS, comma-separated).
# Empty -> empty map -> no Access-Control-Allow-Origin is sent to any origin.
set -euf # f: no glob, so '*' stays a literal
out=/etc/nginx/cors-origins.map
: > "$out"
for o in $(echo "${CORS_ALLOWED_ORIGINS:-}" | tr "," " "); do printf '"%s" "%s";\n' "$o" "$o" >> "$out"; done
