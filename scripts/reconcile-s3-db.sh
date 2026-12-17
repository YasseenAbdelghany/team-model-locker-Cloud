#!/usr/bin/env bash
# reconcile-s3-db.sh: report-only check that S3 and the database agree (issue #13 CORE-05 · R7, R8).
#
# Compares every S3 object version under artifacts/ with the committed artifact versions in PostgreSQL:
#   orphans  S3 versions with no committed record (e.g. an upload that was never committed, or a file
#            copied in by hand); they cost storage and are invisible to users
#   missing  committed records whose S3 version no longer exists; downloads of these would fail
# It NEVER deletes or changes anything.
# Run on   the EC2 host, from the repository (it reads the database through `docker compose exec`):
#            cd /opt/team-model-locker && bash scripts/reconcile-s3-db.sh [--bucket NAME]
# Exit     0 consistent · 1 usage or access problem · 2 differences found
set -euo pipefail
cd "$(dirname "$0")/.."
BUCKET=""
[ "${1:-}" = "--bucket" ] && BUCKET=$2
[ -n "$BUCKET" ] || BUCKET=$(grep '^S3_BUCKET=' .env 2>/dev/null | cut -d= -f2)
[ -n "$BUCKET" ] || { echo "No bucket: pass --bucket or set S3_BUCKET in .env" >&2; exit 1; }
export AWS_DEFAULT_REGION=${AWS_REGION:-us-east-1}
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

aws s3api list-object-versions --bucket "$BUCKET" --prefix artifacts/ \
  --query 'Versions[].[Key,VersionId]' --output text | tr '	' ' ' | grep -v '^None$' | sort > "$TMP/s3.txt" || true
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -F " " -c "SELECT s3_key, s3_version_id FROM artifact_versions WHERE status = '"'"'committed'"'"'"' \
  | grep -v 'SIMULATED-' | sort -u > "$TMP/db.txt"

ORPHANS=$(comm -23 "$TMP/s3.txt" "$TMP/db.txt")
MISSING=$(comm -13 "$TMP/s3.txt" "$TMP/db.txt")

echo "# S3 / database reconciliation · $(date -u '+%Y-%m-%d %H:%M:%S UTC') · bucket $BUCKET (report only)"
echo "S3 object versions under artifacts/ : $(wc -l < "$TMP/s3.txt")"
echo "committed records with an S3 version: $(wc -l < "$TMP/db.txt")   (seeded SIMULATED-* rows ignored)"
echo; echo "## Orphans: in S3, no committed record"
[ -n "$ORPHANS" ] && echo "$ORPHANS" || echo "(none)"
echo; echo "## Missing: committed record, S3 version gone"
[ -n "$MISSING" ] && echo "$MISSING" || echo "(none)"
echo
if [ -z "$ORPHANS$MISSING" ]; then echo "RESULT: consistent"; exit 0; fi
echo "RESULT: differences found. Nothing was deleted; review and clean up by hand if needed."
exit 2
