#!/usr/bin/env bash
# refresh-site-address.sh: points Caddy at this session's public IP (issue #10 CORE-02).
#
# The Learner Lab gives the instance a new public IP every session. This reads the current IP from the
# instance metadata service (IMDSv2) and sets SITE_ADDRESS=<ip-with-dashes>.sslip.io in .env, a free DNS
# name that always resolves to that IP, so Caddy can obtain a public certificate without registering a domain.
# Used by deploy.sh and by model-locker.service before every start.
# Usage  bash infra/ec2/refresh-site-address.sh [path/to/.env]   (default /opt/team-model-locker/.env)
set -euo pipefail
ENV_FILE=${1:-/opt/team-model-locker/.env}
IMDS=http://169.254.169.254
[ -f "$ENV_FILE" ] || { echo "$ENV_FILE not found" >&2; exit 1; }

TOKEN=$(curl -sf -X PUT "$IMDS/latest/api/token" -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
IP=$(curl -sf -H "X-aws-ec2-metadata-token: $TOKEN" "$IMDS/latest/meta-data/public-ipv4")
NAME="${IP//./-}.sslip.io"
if grep -q '^SITE_ADDRESS=' "$ENV_FILE"; then
  sed -i "s#^SITE_ADDRESS=.*#SITE_ADDRESS=$NAME#" "$ENV_FILE"
else
  echo "SITE_ADDRESS=$NAME" >> "$ENV_FILE"
fi
# Bonus stack only: the MCP Host allow-list must follow the name, or /mcp rejects the new one.
if grep -q '^MCP_ALLOWED_HOSTS=.\+' "$ENV_FILE"; then
  sed -i "s#^MCP_ALLOWED_HOSTS=.*#MCP_ALLOWED_HOSTS=$NAME#" "$ENV_FILE"
fi
echo "SITE_ADDRESS=$NAME"
