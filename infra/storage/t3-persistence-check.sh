#!/usr/bin/env bash
# t3-persistence-check.sh: prove the database survives container recreation AND an instance stop/start
# (issue #11 CORE-03 · R4 · test T3).
#
# Run ON THE EC2 HOST as ec2-user. No AWS calls, so no LabRole permission is needed.
#   bash infra/storage/t3-persistence-check.sh before     # notes the known record, then recreates all containers
#   (stop the instance in the console or CloudShell, start it, SSH in again: systemd brings the stack back)
#   bash infra/storage/t3-persistence-check.sh after      # compares with the record noted before
# Both phases append to docs/evidence/T3/<date>_stop-start_ahmed.txt. Commit that file (it holds no secrets:
# run IDs and names are synthetic demo data).
# Exit 0 pass · 1 precondition failed · 2 record changed or missing
set -euo pipefail
cd /opt/team-model-locker
PHASE=${1:-}
case "$PHASE" in before|after) ;; *) echo "usage: $0 before|after" >&2; exit 1 ;; esac
set -a; . ./.env; set +a
OUT=docs/evidence/T3/$(date -u +%F)_stop-start_ahmed.txt
STATE=/data/.t3-known-record          # kept on the EBS volume itself, so it survives the stop/start too
mkdir -p "$(dirname "$OUT")"
exec > >(tee -a "$OUT") 2>&1

q() { docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -c "$1"; }
wait_db() { for _ in $(seq 1 30); do docker compose exec -T db pg_isready -q 2>/dev/null && return 0; sleep 2; done
            echo "db did not become ready" >&2; return 1; }
snapshot() {
  echo "-- $1 ($(date -u +%FT%TZ))"
  echo "host boot time: $(uptime -s)"
  findmnt -no SOURCE,TARGET,FSTYPE /data
  echo "PG_DATA_DIR=$PG_DATA_DIR"
  docker compose ps --format '{{.Service}} {{.Status}}'
  echo "runs: $(q 'SELECT count(*) FROM runs')"
  echo "known record: $(q "SELECT id || ' ' || name FROM runs WHERE id::text = '$(cut -d' ' -f1 "$STATE")'")"
}

echo; echo "===== T3 phase: $PHASE ====="
findmnt -n /data >/dev/null || { echo "/data is not mounted: the EBS volume is missing" >&2; exit 1; }
[ "$PG_DATA_DIR" = /data/postgres ] || { echo "PG_DATA_DIR is '$PG_DATA_DIR', expected /data/postgres" >&2; exit 1; }
wait_db

if [ "$PHASE" = before ]; then
  KNOWN=$(q "SELECT id || ' ' || name FROM runs ORDER BY created_at DESC LIMIT 1")
  [ -n "$KNOWN" ] || { echo "no runs yet: create one first (tests/smoke/workflows.sh)" >&2; exit 1; }
  echo "$KNOWN" | sudo tee "$STATE" >/dev/null
  snapshot "before recreate"
  docker compose up -d --force-recreate
  wait_db
  snapshot "after docker compose up -d --force-recreate"
  [ "$(q "SELECT id || ' ' || name FROM runs WHERE id::text = '$(cut -d' ' -f1 "$STATE")'")" = "$KNOWN" ] \
    || { echo "RESULT: FAIL, record lost after recreate"; exit 2; }
  echo "RESULT: recreate kept the record. Now stop and start the instance, then run: $0 after"
else
  [ -f "$STATE" ] || { echo "run '$0 before' first" >&2; exit 1; }
  KNOWN=$(cat "$STATE")
  snapshot "after instance stop/start"
  if [ "$(q "SELECT id || ' ' || name FROM runs WHERE id::text = '$(cut -d' ' -f1 "$STATE")'")" = "$KNOWN" ]; then
    echo "RESULT: PASS, '$KNOWN' survived container recreation and an instance stop/start"
  else
    echo "RESULT: FAIL, record '$KNOWN' not found after stop/start"; exit 2
  fi
fi
