#!/usr/bin/env bash
# verify-mcp-endpoint.sh: public reachability checks for the MCP URL (BONUS-01d #27).
# Run from a laptop or CloudShell, never from the instance itself.
#
# Usage   bash infra/network/verify-mcp-endpoint.sh <domain>      e.g. 54-161-56-181.sslip.io
# Checks  1. DNS resolves  2. https://<domain>/mcp answers 401 without a token (and /health 200)
#         3. the certificate is valid for the name  4. 5432, 8000 and 8001 time out from outside
set -uo pipefail
HOST=${1:?usage: verify-mcp-endpoint.sh <domain>}
fail=0
# Local test only: TML_CA_FILE=<Caddy local root.crt> trusts Caddy's local CA instead of the public ones.
CA=(); OCA=()
[ -n "${TML_CA_FILE:-}" ] && CA=(--cacert "$TML_CA_FILE") && OCA=(-CAfile "$TML_CA_FILE")
ok()  { echo "PASS  $*"; }
bad() { echo "FAIL  $*"; fail=1; }

IP=$(getent hosts "$HOST" | awk '{print $1; exit}')
[ -n "$IP" ] && ok "DNS: $HOST -> $IP" || bad "DNS: $HOST does not resolve"

code=$(curl "${CA[@]}" -s -o /dev/null -w '%{http_code}' --max-time 20 -X POST "https://$HOST/mcp")
[ "$code" = "401" ] && ok "POST https://$HOST/mcp without a token -> 401" || bad "POST /mcp without a token -> $code (expected 401)"
www=$(curl "${CA[@]}" -sI --max-time 20 -X POST "https://$HOST/mcp" | grep -i '^www-authenticate' | tr -d '\r')
[ -n "$www" ] && ok "$www" || bad "no WWW-Authenticate header on the 401"
code=$(curl "${CA[@]}" -s -o /dev/null -w '%{http_code}' --max-time 20 "https://$HOST/health")
[ "$code" = "200" ] && ok "GET https://$HOST/health -> 200" || bad "GET /health -> $code"

cert=$(echo | openssl s_client -connect "$HOST:443" -servername "$HOST" "${OCA[@]}" -verify_return_error 2>/dev/null)
if echo "$cert" | grep -q 'Verify return code: 0 (ok)'; then
  ok "TLS: certificate verifies for $HOST"
  echo "$cert" | openssl x509 -noout -subject -issuer -enddate 2>/dev/null | sed 's/^/      /'
else
  bad "TLS: certificate does not verify for $HOST"
fi

for port in 5432 8000 8001; do
  if nc -z -w 5 "$HOST" "$port" 2>/dev/null; then bad "port $port is reachable from outside"
  else ok "port $port not reachable from outside (timeout/refused)"; fi
done

echo
[ $fail -eq 0 ] && echo "RESULT: MCP endpoint reachable and locked down" || echo "RESULT: problems found"
exit $fail
