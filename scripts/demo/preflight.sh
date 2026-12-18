#!/usr/bin/env bash
# preflight.sh: one command before a live demo or the discussion: is everything ready? (issues #14, #23)
#
# Run on the instance as ec2-user (Session Manager: `sudo su - ec2-user`):
#   bash /opt/team-model-locker/scripts/demo/preflight.sh              # check only
#   bash /opt/team-model-locker/scripts/demo/preflight.sh --seed-runs  # also add 3 runs if the newest
#                                                                      # sentiment-reviews version has none
# Checks   EBS volume mounted · start-at-boot unit active · SITE_ADDRESS is this session's IP · containers
#          healthy (mcp too when the bonus is on) · /health through the public URL · /mcp answers 401 without a
#          token · MCP_ALLOWED_HOSTS matches the name · runs exist on the newest sentiment-reviews version
# Prints   the URLs to paste into Claude and Codex. Never prints a token.
# Exit     0 ready · 1 something to fix (each FAIL line says what to do)
set -uo pipefail
cd /opt/team-model-locker || exit 1
SEED=0; [ "${1:-}" = "--seed-runs" ] && SEED=1
fail=0
pass() { echo "PASS  $*"; }
bad()  { echo "FAIL  $*"; fail=1; }
get()  { grep "^$1=" .env | tail -1 | cut -d= -f2-; }

SITE=$(get SITE_ADDRESS); HOSTS=$(get MCP_ALLOWED_HOSTS); CF=$(get COMPOSE_FILE)
BONUS=0; [[ "$CF" == *compose.bonus.yaml* ]] && BONUS=1

echo "== Host"
findmnt -rn /data >/dev/null && pass "EBS data volume mounted at /data" || bad "/data not mounted: sudo mount -a, then rerun"
[ "$(systemctl is-active model-locker)" = active ] && pass "model-locker.service active" \
  || bad "model-locker.service not active: sudo systemctl start model-locker"
T=$(curl -sf -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
IP=$(curl -sf -H "X-aws-ec2-metadata-token: $T" http://169.254.169.254/latest/meta-data/public-ipv4)
[ "$SITE" = "${IP//./-}.sslip.io" ] && pass "SITE_ADDRESS=$SITE matches the public IP $IP" \
  || bad "SITE_ADDRESS=$SITE but the IP is $IP: sudo systemctl restart model-locker"

echo "== Containers"
services="db api proxy"; [ $BONUS = 1 ] && services="$services mcp"
for s in $services; do
  h=$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
      "team-model-locker-$s-1" 2>/dev/null || echo missing)
  [ "$h" = healthy ] && pass "$s healthy" || bad "$s is '$h': docker compose ps; docker compose logs --tail 30 $s"
done

echo "== Public endpoint"
body=$(curl -s -m 20 "https://$SITE/health")
[ "$body" = '{"status":"ok"}' ] && pass "https://$SITE/health -> ok" \
  || bad "https://$SITE/health -> '${body:-no answer}' (first start: wait 30 s for the certificate and rerun)"
if [ $BONUS = 1 ]; then
  code=$(curl -s -m 20 -o /dev/null -w '%{http_code}' -X POST "https://$SITE/mcp" -H 'content-type: application/json' -d '{}')
  [ "$code" = 401 ] && pass "POST /mcp without a token -> 401" || bad "POST /mcp without a token -> $code (expected 401)"
  [ -z "$HOSTS" ] || [ "$HOSTS" = "$SITE" ] && pass "MCP_ALLOWED_HOSTS=${HOSTS:-off}" \
    || bad "MCP_ALLOWED_HOSTS=$HOSTS but the name is $SITE: sudo systemctl restart model-locker"
else
  echo "INFO  bonus off (COMPOSE_FILE has no compose.bonus.yaml): MCP checks skipped"
fi

echo "== Demo data"
out=$(TOKEN=$(get SEED_MEMBER_TOKEN) SEED=$SEED docker compose exec -T -e TOKEN -e SEED api python - <<'EOF' 2>&1
import json, os, urllib.request

H = {"Authorization": "Bearer " + os.environ["TOKEN"], "Content-Type": "application/json"}


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request("http://localhost:8000" + path, method=method, headers=H, data=data)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def latest(kind, name=None):
    for a in call("GET", f"/artifacts?kind={kind}"):
        if name in (None, a["name"]):
            v = next((v for v in call("GET", f"/artifacts/{a['id']}/versions") if v["status"] == "committed"), None)
            if v:
                return v
    return None


ds = latest("dataset", "sentiment-reviews")
if ds is None:
    print("NODATA")
else:
    runs = call("GET", f"/leaderboard?dataset_version_id={ds['id']}&metric=f1&limit=20").get("runs", [])
    if not runs and os.environ.get("SEED") == "1":
        ck = latest("checkpoint")
        for name, f1 in [("baseline-lr", 0.81), ("distilbert-v1", 0.88), ("distilbert-v2", 0.91)]:
            call("POST", "/runs", {"name": name, "dataset_version_id": ds["id"], "checkpoint_version_id": ck["id"],
                                   "metrics": {"f1": f1, "accuracy": round(f1 + 0.02, 2)}})
        runs = [1, 2, 3]
    print(f"OK v{ds['version']} {len(runs)}")
EOF
)
case "$out" in
  "OK v"*" 0") bad "newest sentiment-reviews version ${out#OK } has no runs: rerun with --seed-runs" ;;
  "OK v"*)     set -- $out; pass "newest sentiment-reviews version $2 has $3 run(s) to rank and promote" ;;
  NODATA)      bad "no committed sentiment-reviews version: the database seed is missing" ;;
  *)           bad "could not query the API: ${out:0:200}" ;;
esac

echo
if [ $fail = 0 ]; then
  echo "READY. Today's addresses:"
  echo "  App and API docs   https://$SITE/docs"
  [ $BONUS = 1 ] && echo "  Claude connector   https://$SITE/mcp   (remove the old connector, add this URL, header Authorization: Bearer <member token>)"
  [ $BONUS = 1 ] && echo "  Codex config.toml  url = \"https://$SITE/mcp\""
else
  echo "NOT READY: fix the FAIL lines above and run this again."
fi
exit $fail
