#!/usr/bin/env bash
# Checks a running Nexora address from the outside. It signs in nowhere and changes nothing.
#   bash smoke.sh https://pilot.example.com
# For a local test with a fixed host name: HOST_HEADER=pilot.example.com bash smoke.sh http://127.0.0.1:8000
BASE="${1:?usage: bash smoke.sh https://your-address}"
BASE="${BASE%/}"
HOST_ARGS=(); [ -n "$HOST_HEADER" ] && HOST_ARGS=(-H "Host: $HOST_HEADER")
fail=0
check() { # name, expected, actual
  if [ "$2" = "$3" ]; then echo "  ok    $1"; else echo "  FAIL  $1 (expected $2, got $3)"; fail=1; fi
}
code() { curl -s -o /dev/null -w '%{http_code}' --max-time 15 "${HOST_ARGS[@]}" "$@"; }
header() { curl -sI --max-time 15 "${HOST_ARGS[@]}" "$2" | tr -d '\r' | grep -i "^$1:" | head -1; }
has() { if [ -n "$3" ] && echo "$3" | grep -qi "$2"; then echo "  ok    $1"; else echo "  FAIL  $1"; fail=1; fi; }

echo "Checking $BASE"
health=$(curl -s --max-time 15 "${HOST_ARGS[@]}" "$BASE/health")
has "health is ok" '"status":"ok"' "$health"
has "database reachable" '"reachable":true' "$health"
check "page loads" 200 "$(code "$BASE/")"
check "app links work (deep link)" 200 "$(code "$BASE/settings")"
check "tasks need sign-in" 401 "$(code "$BASE/api/v1/tasks")"
check "calendar needs sign-in" 401 "$(code "$BASE/api/v1/briefing/today")"
check "account deletion needs sign-in" 401 "$(code -X DELETE "$BASE/api/v1/account/data")"
check "API docs are off" 404 "$(code "$BASE/docs")"
check "API schema is off" 404 "$(code "$BASE/openapi.json")"
check "development sign-in is off" 404 "$(code -X POST -H 'content-type: application/json' -d '{"email":"x@example.test"}' "$BASE/api/v1/auth/dev/login")"
has "content security policy" "default-src 'self'" "$(header content-security-policy "$BASE/")"
has "frame protection" "DENY" "$(header x-frame-options "$BASE/")"
has "no caching of data" "no-store" "$(header cache-control "$BASE/api/v1/tasks")"
case "$BASE" in https://*) has "HSTS" "max-age" "$(header strict-transport-security "$BASE/")";; *) echo "  skip  HSTS (not https)";; esac
status=$(curl -s -o /dev/null -w '%{redirect_url}' --max-time 15 "${HOST_ARGS[@]}" "$BASE/api/v1/auth/google/login")
has "Google sign-in redirect" "accounts.google.com" "$status"
[ $fail -eq 0 ] && echo "All checks passed." || echo "Some checks FAILED."
exit $fail
