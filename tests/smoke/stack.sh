#!/usr/bin/env bash
# stack.sh: checks the running Compose stack and times a failure drill (T2, T3, T8; #12 CORE-04).
#
# Usage    bash tests/smoke/stack.sh               read-only checks (T2)
#          bash tests/smoke/stack.sh --recreate    also restarts and recreates every container (T3)
#          bash tests/smoke/stack.sh --drill       also stops the database, then recovers it (T8)
#          Save the evidence:  ... | tee docs/evidence/T2/<date>_stack-checks_<member>.txt
# Run on   the Docker host, in a clone with its .env: the EC2 host or a laptop. The header names the host.
# Needs    bash, curl, python3 (or python), docker compose
# Effects  --recreate and --drill cause a short outage; --recreate adds one test run to the database.
#          No volume or data is ever deleted. If the drill is interrupted, the database is started again.
# Exit     0 all checks passed · 1 at least one failed · 2 bad usage
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 2
RECREATE=0; DRILL=0
for arg in "$@"; do
  case $arg in
    --recreate) RECREATE=1 ;;
    --drill) DRILL=1 ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done
[ -f .env ] || { echo ".env not found: run this in the deployed clone" >&2; exit 2; }

env_value() { sed -n "s/^$1=//p" .env | tail -1 | tr -d '\r'; }
SITE=$(env_value SITE_ADDRESS); SITE=${SITE:-localhost}
TOKEN=$(env_value SEED_MEMBER_TOKEN)
PY=$(command -v python3 || command -v python) || { echo "python not found" >&2; exit 2; }
WAIT_SECONDS=180
FAILS=0

pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }
check() { if [ "$2" = "$3" ]; then pass "$1 ($2)"; else fail "$1 (expected $3, got ${2:-nothing})"; fi; }
# Always talks to this host's own proxy, whatever the DNS name currently points at.
site_curl() { curl -sk --max-time 10 --resolve "$SITE:443:127.0.0.1" "$@"; }
code() { site_curl -o /dev/null -w '%{http_code}' "$@"; }
inspect() { docker inspect -f "$2" "$(docker compose ps -aq "$1")" 2>/dev/null; }
health() { inspect "$1" '{{.State.Health.Status}}'; }
in_api() { docker compose exec -T api python -c "$1" 2>/dev/null | tr -d '\r'; }

# wait_for DESCRIPTION COMMAND EXPECTED -> prints the seconds it took; fails after WAIT_SECONDS
wait_for() {
  local start=$SECONDS
  until [ "$($2)" = "$3" ]; do
    [ $((SECONDS - start)) -ge "$WAIT_SECONDS" ] && { fail "$1 (still not $3 after $WAIT_SECONDS s)"; return 1; }
    sleep 1
  done
  pass "$1 (after $((SECONDS - start)) s)"
}
site_health() { code "https://$SITE/health"; }
api_health() { health api; }

echo "# Team Model Locker stack checks · $(date -u '+%Y-%m-%d %H:%M:%S UTC') · host $(uname -n) · site $SITE"
echo "# commit $(git rev-parse --short HEAD 2>/dev/null || echo unknown) · Docker $(docker version -f '{{.Server.Version}}') · PG_DATA_DIR=$(env_value PG_DATA_DIR)"

echo; echo "## T2 · Container cooperation"
docker compose ps
for s in proxy api db; do check "$s is healthy" "$(health $s)" healthy; done
check "GET /health through the proxy" "$(site_health)" 200
if curl -s -o /dev/null --max-time 10 --resolve "$SITE:443:127.0.0.1" "https://$SITE/health"; then
  echo "INFO  certificate: trusted by this host"
else
  echo "INFO  certificate: NOT trusted by this host (expected with a local Caddy CA, a problem on EC2)"
fi
check "proxy publishes exactly 80 and 443" \
  "$(inspect proxy '{{range $p, $b := .HostConfig.PortBindings}}{{$p}}{{"\n"}}{{end}}' | sort | xargs)" "443/tcp 80/tcp"
for s in api db; do check "$s publishes no port" "$(inspect $s '{{len .HostConfig.PortBindings}}')" 0; done
check "api runs as a non-root user" "$(docker compose exec -T api id -u 2>/dev/null | tr -d '\r')" 10001
check "backend network is internal" "$(docker network inspect -f '{{.Internal}}' tml-backend 2>/dev/null)" true
check "api reaches db:5432" "$(in_api "import socket; socket.create_connection(('db', 5432), 5); print('connected')")" connected
check "db is only on the backend network" \
  "$(inspect db '{{range $n, $c := .NetworkSettings.Networks}}{{$n}} {{end}}')" "tml-backend "
echo "INFO  packaging tools in the api image: $(docker compose exec -T api sh -c 'for t in pip setuptools wheel; do command -v $t; done' 2>/dev/null | tr -d '\r' | xargs echo) (empty = none)"
echo "INFO  database files: $(inspect db '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Type}} {{.Source}}{{end}}{{end}}')"
echo "INFO  last api log lines:"; docker compose logs --no-color --tail 5 api

if [ "$RECREATE" = 1 ]; then
  echo; echo "## T3 · Persistence across container recreation"
  run=$(site_curl -X POST "https://$SITE/runs" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
    -d '{"name":"stack-check","dataset_version_id":"11111111-1111-1111-1111-111111111111","checkpoint_version_id":"22222222-2222-2222-2222-222222222222","metrics":{"f1":0.81}}')
  id=$("$PY" -c "import json,sys; print(json.loads(sys.argv[1])['id'])" "$run" 2>/dev/null | tr -d '\r')
  if [ -z "$id" ]; then
    fail "create a run (got: $run)"
  else
    get_run() { site_curl "https://$SITE/runs/$id" -H "Authorization: Bearer $TOKEN"; }
    before=$(get_run); echo "INFO  before: $before"
    docker compose restart api >/dev/null 2>&1
    wait_for "healthy after docker compose restart api" site_health 200
    check "same run after the restart" "$(get_run)" "$before"
    old=$(docker compose ps -aq db)
    docker compose up -d --force-recreate >/dev/null 2>&1
    wait_for "healthy after docker compose up -d --force-recreate" site_health 200
    if [ "$(docker compose ps -aq db)" != "$old" ]; then pass "db runs in a new container"; else fail "db container was not recreated"; fi
    check "same run after the recreation" "$(get_run)" "$before"
  fi
fi

if [ "$DRILL" = 1 ]; then
  echo; echo "## T8 · Failure drill: the database stops"
  trap 'docker compose start db >/dev/null 2>&1' EXIT
  wait_for "api healthy before the drill" api_health healthy
  echo "INFO  failure: docker compose stop db at $(date -u +%H:%M:%S)"
  docker compose stop db >/dev/null 2>&1
  wait_for "detection: /health answers 503" site_health 503
  wait_for "detection: api container turns unhealthy" api_health unhealthy
  echo "INFO  diagnosis:"; docker compose ps -a; docker compose logs --no-color --tail 5 api
  echo "INFO  recovery: docker compose start db at $(date -u +%H:%M:%S)"
  recovery=$SECONDS
  docker compose start db >/dev/null 2>&1
  wait_for "recheck: /health answers 200" site_health 200
  wait_for "recheck: api container is healthy" api_health healthy
  echo "INFO  measured recovery time: $((SECONDS - recovery)) s from 'start db' to a healthy api"
fi

echo
if [ "$FAILS" -eq 0 ]; then echo "RESULT: all checks passed"; exit 0; fi
echo "RESULT: $FAILS check(s) failed"; exit 1
