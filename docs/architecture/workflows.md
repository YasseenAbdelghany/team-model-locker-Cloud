# Workflow traces

**Owner:** Ahmed Khaled Ahmed · **Issue:** CORE-01 (#9) · **Diagram:** [architecture.png](architecture.png) (source: [architecture.py](architecture.py))

Each step names the layer it crosses and what it reads (R) or writes (W). Layers: **identity** (bearer token, LabRole) → **network** (IGW, route table, security group, Caddy) → **containers** (api, db) → **storage** (EBS, S3).

> Status: written against contract v1.1 and the target deployment. Steps marked ⏳ depend on code or AWS resources that are not merged or deployed yet (APP-00 #15, APP-01 #16/#17/#18, APP-02b #21, CORE-02/03/04). Each implementer confirms their rows in a comment on #9.

## Workflow 1 · Upload, verify and retrieve an exact artifact version

| # | Step | Identity | Network | Containers | Storage |
|---|---|---|---|---|---|
| 1 | `POST /artifact-versions {kind, name, filename, size_bytes, sha256}` | Bearer token → `users.token_hash` (SHA-256) ⏳ APP-00 | Client → IGW → `tml-public-rt` → `tml-web-sg` allows 443 → Caddy terminates TLS → `api:8000` on the internal Compose network | api: R `artifacts`, W `artifact_versions` (status `pending`, next `version_number`) | db files on EBS `/data/postgres` (W) |
| 2 | API presigns a PUT for `artifacts/<kind>/<artifact_id>/<filename>`, 15 min ⏳ APP-01a | Signed with **LabRole** temporary credentials from IMDSv2; no access keys | None: presigning is a local computation | api: returns `upload_url` | — |
| 3 | Client `PUT`s the bytes directly to S3 | Signature in the URL (expires after 900 s) | Client → S3 public endpoint over HTTPS; **bytes never pass through EC2** | — | S3: W a new object version; response header `x-amz-version-id` |
| 4 | `POST /artifact-versions/{id}/commit {s3_version_id}` ⏳ APP-01b | Bearer token | Same path as step 1 | api: R `artifact_versions` | — |
| 5 | API `HEAD`s that exact version and compares size and SHA-256 | LabRole | api → `tml-public-rt` prefix-list route → **S3 gateway endpoint** (no internet path, no NAT) | api: W `status = committed` + `s3_version_id`, or `failed` + `failure_reason` | S3: R object metadata |
| 6 | `GET /artifact-versions/{id}/download` | Bearer token, then LabRole signs a GET with `VersionId=<s3_version_id>` | Response via Caddy; the download itself goes client → S3 | api: R `artifact_versions` (must be `committed`) | S3: R that exact version for 15 min |
| 7 | `POST /artifact-versions/{id}/restore` | Bearer token + LabRole | api → S3 gateway endpoint | api: W new `artifact_versions` row with `restored_from_version_id` | S3: `CopyObject` of the old version on top → new version id |

**Failure handling.** A PUT that never happened, or bytes that do not match, end as `failed`; `POST /runs` refuses a `failed` or `pending` version with 409 (tested in `app/tests/test_runs.py`).

## Workflow 2 · Log runs, compare scores and promote a release

| # | Step | Identity | Network | Containers | Storage |
|---|---|---|---|---|---|
| 1 | `POST /runs {name, dataset_version_id, checkpoint_version_id, metrics}` | Bearer token; `created_by` = caller (implemented, APP-02a) | IGW → SG 443 → Caddy → api | api: R both versions `FOR SHARE` (must be committed and of the right kind, else 409); validates metric names and finite values (else 422); W `runs` + `run_metrics` in one transaction | EBS (W) |
| 2 | `GET /runs?dataset_version_id=…` | Bearer token | same | api: R `runs` via `runs_dataset_version_idx` | EBS (R) |
| 3 | `GET /leaderboard?dataset_version_id=…&metric=f1` ⏳ APP-02b | Bearer token | same | api: R `run_metrics` via `run_metrics_name_value_idx (metric_name, value DESC)` | EBS (R) |
| 4 | `POST /releases {run_id}` ⏳ APP-02b | Bearer token, role must be `lead` (member → 403) | same | api: W `releases` with the run's exact `checkpoint_version_id` | EBS (W) |
| 5 | Trace (below) | `psql` inside the db container (admin over SSH /32) | SSH 22 → host → `docker compose exec db` | db: R joins | EBS (R) |

## Trace query: from a leaderboard score to exact S3 versions

The query lives in [`db/queries/trace.sql`](../../db/queries/trace.sql) and is covered by `test_trace_query_returns_exact_s3_versions`. It takes a run id or a release id; for a release it uses the checkpoint version the release pinned.

```bash
docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -v run_id="'<run uuid>'" -v release_id=NULL < db/queries/trace.sql
```

Example result (local PostgreSQL 16, seeded synthetic versions, 2026-12-17; S3 ids are the `SIMULATED-…` seed placeholders until Workflow 1 writes real versions; replace with an EC2 run before submission):

```text
 run_name | metric_name | value |      dataset      | dataset_version | dataset_s3_version_id |      checkpoint      | checkpoint_version | checkpoint_s3_version_id
----------+-------------+-------+-------------------+-----------------+-----------------------+----------------------+--------------------+--------------------------
 baseline | accuracy    |  0.93 | sentiment-reviews |               1 | SIMULATED-dataset-v1  | distilbert-sentiment |                  1 | SIMULATED-checkpoint-v1
 baseline | f1          |  0.91 | sentiment-reviews |               1 | SIMULATED-dataset-v1  | distilbert-sentiment |                  1 | SIMULATED-checkpoint-v1
```

So "F1 = 0.91" points at exactly one dataset object version and one checkpoint object version; downloading either with its `VersionId` returns the bytes that produced the score, even if `best.ckpt` was uploaded again later.

## Review sign-off

| Part | Implementer | Reviewed in #9 |
|---|---|---|
| Identity (tokens, LabRole) | Muhammed | ⬜ |
| Network (IGW, routes, SG) | Yasseen | ⬜ |
| Containers (Caddy, api, db) | Arsany | ⬜ |
| Storage (EBS, S3) | Muhammed, Arsany | ⬜ |
| Leaderboard and releases | Mostafa | ⬜ |
