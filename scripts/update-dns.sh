#!/usr/bin/env bash
# update-dns.sh: optional stable name for the MCP URL (BONUS-01d #27).
#
# By default the stack uses <ip-with-dashes>.sslip.io (infra/ec2/refresh-site-address.sh), which needs no
# account but changes with every Learner Lab session, so the Claude connector URL changes too. If the team
# registers a free DuckDNS name, this script points it at the instance's current public IP and sets
# SITE_ADDRESS to it, so the MCP URL stays https://<name>.duckdns.org/mcp across restarts.
#
# Needs in .env (never in Git):  DUCKDNS_DOMAIN=<name>   (without .duckdns.org)
#                                DUCKDNS_TOKEN=<token from duckdns.org>
# Usage   bash scripts/update-dns.sh [path/to/.env]   (default /opt/team-model-locker/.env)
# Run it after refresh-site-address.sh (e.g. as a second ExecStartPre in model-locker.service).
set -euo pipefail
ENV_FILE=${1:-/opt/team-model-locker/.env}
IMDS=http://169.254.169.254
[ -f "$ENV_FILE" ] || { echo "$ENV_FILE not found" >&2; exit 1; }

DOMAIN=$(grep -E '^DUCKDNS_DOMAIN=' "$ENV_FILE" | cut -d= -f2- || true)
TOKEN=$(grep -E '^DUCKDNS_TOKEN=' "$ENV_FILE" | cut -d= -f2- || true)
if [ -z "$DOMAIN" ] || [ -z "$TOKEN" ]; then
  echo "DUCKDNS_DOMAIN/DUCKDNS_TOKEN not set: keeping the sslip.io name"; exit 0
fi

IMDS_TOKEN=$(curl -sf -X PUT "$IMDS/latest/api/token" -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
IP=$(curl -sf -H "X-aws-ec2-metadata-token: $IMDS_TOKEN" "$IMDS/latest/meta-data/public-ipv4")

# DuckDNS only takes the token in the query string. Pass the URL through a curl config on stdin so the
# token never appears in the process list or the shell history, and never print it.
ANSWER=$(printf 'url = "https://www.duckdns.org/update?domains=%s&token=%s&ip=%s"\n' "$DOMAIN" "$TOKEN" "$IP" \
  | curl -sf --max-time 15 -K -)
[ "$ANSWER" = "OK" ] || { echo "DuckDNS update failed (answer: ${ANSWER:-none})" >&2; exit 1; }

NAME="$DOMAIN.duckdns.org"
sed -i "s#^SITE_ADDRESS=.*#SITE_ADDRESS=$NAME#" "$ENV_FILE"
if grep -q '^MCP_ALLOWED_HOSTS=' "$ENV_FILE"; then
  sed -i "s#^MCP_ALLOWED_HOSTS=.*#MCP_ALLOWED_HOSTS=$NAME#" "$ENV_FILE"
fi
echo "A $NAME -> $IP; SITE_ADDRESS=$NAME"
