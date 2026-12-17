#!/usr/bin/env bash
# workflows.sh: end-to-end check of both user workflows against a running deployment (T1, T4; #14, #22).
#
# Usage    BASE_URL=https://<host> MEMBER_TOKEN=... LEAD_TOKEN=... bash tests/smoke/workflows.sh
#          On the EC2 host the tokens can be read from .env:
#            cd /opt/team-model-locker && set -a && . ./.env && set +a
#            BASE_URL=https://$SITE_ADDRESS MEMBER_TOKEN=$SEED_MEMBER_TOKEN LEAD_TOKEN=$SEED_LEAD_TOKEN bash tests/smoke/workflows.sh
# Needs    bash, curl, python3 (CloudShell, the EC2 host, Git Bash with Python)
# Does     Workflow 1: uploads two versions of a synthetic dataset through presigned URLs straight to S3,
#          commits them, downloads the OLD version and compares its SHA-256, restores it, and shows that a
#          tampered upload is refused. Workflow 2: logs runs, ranks one dataset version, checks that a member
#          cannot promote and a lead can. Every check prints PASS or FAIL. Tokens are never printed.
# Exit     0 all checks passed · 1 at least one failed · 2 bad usage
set -uo pipefail
: "${BASE_URL:?set BASE_URL}" "${MEMBER_TOKEN:?set MEMBER_TOKEN}" "${LEAD_TOKEN:?set LEAD_TOKEN}"
CURL_OPTS=(-s -k --max-time 60)
RUN_ID=$(date -u +%Y%m%d%H%M%S)
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
FAILS=0

pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }
check() { if [ "$2" = "$3" ]; then pass "$1 ($2)"; else fail "$1 (expected $3, got $2)"; fi; }
json() { python3 -c "import json,sys; d=json.load(sys.stdin); print(eval(sys.argv[1], {}, {'d': d}))" "$1"; }

# api METHOD PATH TOKEN [JSON] -> body in $WORK/body, status code on stdout
api() {
  local args=("${CURL_OPTS[@]}" -o "$WORK/body" -w '%{http_code}' -X "$1" "$BASE_URL$2")
  [ -n "$3" ] && args+=(-H "Authorization: Bearer $3")
  [ -n "${4:-}" ] && args+=(-H 'Content-Type: application/json' -d "$4")
  curl "${args[@]}"
}
body() { cat "$WORK/body"; }
sha256() { python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$1"; }

# upload KIND NAME FILE [DECLARED_FILE] -> prints "<version_id> <commit_http_code>"
upload() {
  local kind=$1 name=$2 file=$3 declared=${4:-$3} code id url s3v
  code=$(api POST /artifact-versions "$MEMBER_TOKEN" \
    "{\"kind\":\"$kind\",\"name\":\"$name\",\"filename\":\"$(basename "$file")\",\"size_bytes\":$(wc -c < "$declared"),\"sha256\":\"$(sha256 "$declared")\"}")
  [ "$code" = 201 ] || { echo "- $code"; return; }
  id=$(body | json "d['id']"); url=$(body | json "d['upload_url']")
  s3v=$(curl -s --max-time 60 -X PUT --upload-file "$file" -D - -o /dev/null "$url" \
        | tr -d '\r' | awk -F': ' 'tolower($1)=="x-amz-version-id"{print $2}')
  code=$(api POST "/artifact-versions/$id/commit" "$MEMBER_TOKEN" "{\"s3_version_id\":\"$s3v\"}")
  echo "$id $code"
}

echo "# Team Model Locker end-to-end check · $(date -u '+%Y-%m-%d %H:%M:%S UTC') · $BASE_URL"

echo; echo "## Basics"
check "GET /health is public" "$(api GET /health "")" 200
check "GET /me without a token is rejected" "$(api GET /me "")" 401
check "GET /me with a wrong token is rejected" "$(api GET /me "not-a-real-token")" 401
api GET /me "$MEMBER_TOKEN" >/dev/null; check "member token resolves to" "$(body | json "d['role']")" member
api GET /me "$LEAD_TOKEN" >/dev/null;   check "lead token resolves to" "$(body | json "d['role']")" lead

echo; echo "## Workflow 1: upload, verify and retrieve an exact artifact version"
DATASET="smoke-reviews-$RUN_ID"
printf 'id,text,label\n1,great movie,1\n' > "$WORK/reviews.csv"; cp "$WORK/reviews.csv" "$WORK/v1.csv"
read -r V1 C1 <<< "$(upload dataset "$DATASET" "$WORK/reviews.csv")"
check "v1 uploaded to S3 and committed" "$C1" 200
printf 'id,text,label\n1,great movie,1\n2,boring plot,0\n' > "$WORK/reviews.csv"
read -r V2 C2 <<< "$(upload dataset "$DATASET" "$WORK/reviews.csv")"
check "v2 (same name, new content) committed" "$C2" 200
api GET "/artifact-versions/$V1" "$MEMBER_TOKEN" >/dev/null; S3V1=$(body | json "d['s3_version_id']"); KEY=$(body | json "d['s3_key']"); ART=$(body | json "d['artifact_id']")
api GET "/artifact-versions/$V2" "$MEMBER_TOKEN" >/dev/null; S3V2=$(body | json "d['s3_version_id']")
check "v1 and v2 share one S3 key" "$(body | json "d['s3_key']")" "$KEY"
if [ "$S3V1" != "$S3V2" ]; then pass "S3 kept two different VersionIds"; else fail "S3 VersionIds are equal"; fi

check "download link for v1" "$(api GET "/artifact-versions/$V1/download" "$MEMBER_TOKEN")" 200
DL=$(body | json "d['download_url']")
curl -s --max-time 60 -o "$WORK/downloaded.csv" "$DL"
check "downloaded old version matches v1 byte for byte" "$(sha256 "$WORK/downloaded.csv")" "$(sha256 "$WORK/v1.csv")"
check "link expires in (seconds)" "$(body | json "d['expires_in']")" 900
check "unsigned request to the same object is denied" \
  "$(curl -s -o /dev/null -w '%{http_code}' "${DL%%\?*}")" 403

check "restore v1 as a new version" "$(api POST "/artifact-versions/$V1/restore" "$MEMBER_TOKEN")" 201
check "restored version number" "$(body | json "d['version']")" 3
api GET "/artifacts/$ART/versions" "$MEMBER_TOKEN" >/dev/null
check "history keeps every version" "$(body | json "[v['version'] for v in d]")" "[3, 2, 1]"

printf 'id,text,label\n1,great movie,0\n' > "$WORK/tampered.csv"     # same size as v1, different bytes
read -r BAD CBAD <<< "$(upload dataset "$DATASET" "$WORK/tampered.csv" "$WORK/v1.csv")"
check "tampered upload is refused" "$CBAD" 409
api GET "/artifact-versions/$BAD" "$MEMBER_TOKEN" >/dev/null
check "tampered version stored as" "$(body | json "d['status']")" failed

echo; echo "## Workflow 2: log runs, compare scores and promote a release"
printf 'synthetic checkpoint %s\n' "$RUN_ID" > "$WORK/best.ckpt"
read -r CKPT CCK <<< "$(upload checkpoint "smoke-model-$RUN_ID" "$WORK/best.ckpt")"
check "checkpoint committed" "$CCK" 200
run() { api POST /runs "$MEMBER_TOKEN" "{\"name\":\"$1\",\"dataset_version_id\":\"$2\",\"checkpoint_version_id\":\"$CKPT\",\"metrics\":{\"f1\":$3,\"accuracy\":0.9}}"; }
check "run A on v1 (f1 0.80)" "$(run "A-$RUN_ID" "$V1" 0.80)" 201; RA=$(body | json "d['id']")
check "run B on v1 (f1 0.90)" "$(run "B-$RUN_ID" "$V1" 0.90)" 201; RB=$(body | json "d['id']")
check "run C on v2 (f1 0.99)" "$(run "C-$RUN_ID" "$V2" 0.99)" 201; RC=$(body | json "d['id']")
check "run on the failed version is refused" "$(run "bad-$RUN_ID" "$BAD" 0.5)" 409

api GET "/leaderboard?dataset_version_id=$V1&metric=f1" "$MEMBER_TOKEN" >/dev/null
check "leaderboard for v1 ranks B then A" "$(body | json "[r['run_id'] for r in d['runs']]")" "['$RB', '$RA']"
if body | grep -q "$RC"; then fail "higher score on v2 leaked into the v1 ranking"; else pass "higher score on v2 is not in the v1 ranking"; fi

check "member cannot promote" "$(api POST /releases "$MEMBER_TOKEN" "{\"run_id\":\"$RB\"}")" 403
check "lead promotes the winner" "$(api POST /releases "$LEAD_TOKEN" "{\"run_id\":\"$RB\",\"note\":\"smoke $RUN_ID\"}")" 201
check "release pins the exact checkpoint version" "$(body | json "d['checkpoint_version']['id']")" "$CKPT"
api GET /releases "$MEMBER_TOKEN" >/dev/null
check "newest release is the one just promoted" "$(body | json "d[0]['run_id']")" "$RB"

echo
if [ "$FAILS" -eq 0 ]; then echo "RESULT: all checks passed"; exit 0; fi
echo "RESULT: $FAILS check(s) failed"; exit 1
