# API and data contract

> **Status: v1.2 · 2026-12-17** (v1.0 frozen for B-01; see the change log). Owner: Ahmed (B-01). Implemented by `db/init/001_schema.sql` and `app/src/locker/`. Identifiers to be confirmed by Muhammed (B-03) and the artifact lifecycle by Arsany (APP-01b) in a comment on #3. From now on, change this file first and the code second, in the same PR.

This contract is what lets four people write code at the same time: Ahmed (runs), Arsany (artifact records), Muhammed (storage and auth) and Mostafa (leaderboard and releases).

## Data model

```mermaid
erDiagram
    users ||--o{ artifact_versions : uploads
    users ||--o{ runs : logs
    users ||--o{ releases : promotes
    artifacts ||--o{ artifact_versions : has
    artifact_versions ||--o{ runs : "dataset version of"
    artifact_versions ||--o{ runs : "checkpoint version of"
    runs ||--|{ run_metrics : records
    runs ||--o{ releases : "promoted as"

    users {
        uuid id PK
        text username UK
        text role "member or lead"
        text token_hash UK "SHA-256 of the bearer token"
        timestamptz created_at
    }
    artifacts {
        uuid id PK
        text kind "dataset or checkpoint"
        text name "unique per kind"
        timestamptz created_at
    }
    artifact_versions {
        uuid id PK
        uuid artifact_id FK
        int version_number "1, 2, 3 per artifact"
        text filename
        text s3_key
        text s3_version_id "null until committed"
        bigint size_bytes
        text sha256 "hex, sent by the client"
        text status "pending, committed or failed"
        text failure_reason
        uuid restored_from_version_id FK
        uuid created_by FK
        timestamptz created_at
        timestamptz committed_at
    }
    runs {
        uuid id PK
        text name
        uuid dataset_version_id FK
        uuid checkpoint_version_id FK
        uuid created_by FK
        timestamptz created_at
    }
    run_metrics {
        uuid run_id PK, FK
        text metric_name PK "lowercase, e.g. f1"
        float8 value
    }
    releases {
        uuid id PK
        uuid run_id FK
        uuid checkpoint_version_id FK "copied from the run"
        uuid promoted_by FK
        text note
        timestamptz promoted_at
    }
```

**Constraints to enforce**

- `artifacts`: `UNIQUE (kind, name)`, `CHECK (kind IN ('dataset','checkpoint'))`.
- `artifact_versions`: `UNIQUE (artifact_id, version_number)`, `CHECK (status IN ('pending','committed','failed'))`, `s3_version_id` required when `committed`.
- `runs`: the dataset version must be a committed `dataset`; the checkpoint version must be a committed `checkpoint`. Enforced in the API (and optionally a trigger).
- `users`: `CHECK (role IN ('member','lead'))`.
- `run_metrics`: `metric_name` matches `^[a-z][a-z0-9_]{0,31}$`; `value` is `DOUBLE PRECISION` and finite (no NaN or infinity).
- `artifact_versions.sha256`: 64 lowercase hex characters.
- Indexes: `runs (dataset_version_id)`, `run_metrics (metric_name, value DESC)`.

## Identifiers and S3 layout

| Identifier | Example | Used for |
|---|---|---|
| `artifact_versions.id` | `2f0c…` (UUID) | Every API call and every foreign key |
| `version_number` | `3` → shown as `v3` | Humans: "best F1 on dataset v3" |
| `s3_key` | `artifacts/dataset/7a1e…/reviews.csv` | Same key for every version of one artifact, so S3 versioning stacks them |
| `s3_version_id` | `3HL4kqtJlcpXroDTDmJ…` | Exact retrieval and restore |

## Artifact version lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: POST /artifact-versions
    pending --> committed: commit, S3 version exists and size + SHA-256 match
    pending --> failed: commit, object missing or mismatch
    committed --> [*]
    failed --> [*]
```

Only `committed` versions can be downloaded, restored or referenced by a run. A `failed` version stays in history for traceability but is never usable.

## Endpoints

All endpoints except `/health` require `Authorization: Bearer <token>` (APP-00). JSON in, JSON out.

| Method | Path | Purpose | Role | Owner | Milestone |
|---|---|---|---|---|---|
| GET | `/health` | Liveness and database check, used by the Docker health check | public | Ahmed | B |
| GET | `/me` | Who am I (username, role); used by the bonus MCP server to resolve tokens | member | Muhammed | C |
| POST | `/runs` | Record a run on one dataset version and one checkpoint version with metrics | member | Ahmed | B |
| GET | `/runs/{run_id}` | One run with its metrics and the versions it references | member | Ahmed | B |
| GET | `/runs?dataset_version_id=&limit=20&offset=0` | Runs, newest first, optionally only on one dataset version; `limit` 1–100 | member | Ahmed | C |
| POST | `/artifact-versions` | Create a pending version and return a presigned PUT URL | member | Arsany | C |
| POST | `/artifact-versions/{id}/commit` | Verify the uploaded S3 version, mark committed or failed | member | Arsany | C |
| GET | `/artifact-versions/{id}` | Metadata of one version | member | Arsany | C |
| GET | `/artifact-versions/{id}/download` | 15-minute presigned GET for that exact S3 version | member | Arsany | C |
| POST | `/artifact-versions/{id}/restore` | Copy that S3 version to a new latest version, create a new committed record | member | Arsany | C |
| GET | `/artifacts?kind=` | List artifacts | member | Arsany | C |
| GET | `/artifacts/{artifact_id}/versions` | Version history of one artifact | member | Arsany | C |
| GET | `/leaderboard?dataset_version_id=&metric=f1&limit=10` | Rank runs on one dataset version by one metric | member | Mostafa | C |
| POST | `/releases` | Promote a run's exact checkpoint version to release | **lead** | Mostafa | C |
| GET | `/releases` | Release history, newest first | member | Mostafa | C |
| GET | `/team` | Every user with uploads, failed uploads, runs, releases and last activity | **lead** | Yasseen | C |
| GET | `/activity?limit=20` | Latest uploads, failed uploads, runs and promotions across the team | **lead** | Yasseen | C |
| GET | `/` | Web dashboard (HTML, not in the OpenAPI schema); signs in with the same bearer token | public page | Yasseen | C |

Storage calls (presign, head, copy) live in `services/storage.py` (Muhammed, APP-01a); the routers above call it.

### Examples

`POST /runs`

```json
{
  "name": "distilbert-lr3e-5",
  "dataset_version_id": "11111111-1111-1111-1111-111111111111",
  "checkpoint_version_id": "22222222-2222-2222-2222-222222222222",
  "metrics": { "f1": 0.91, "accuracy": 0.93 }
}
```

`201 Created`

```json
{
  "id": "6b1f2a7e-…",
  "name": "distilbert-lr3e-5",
  "dataset_version": { "id": "1111…", "artifact": "sentiment-reviews", "version": 1, "s3_version_id": "SIMULATED-dataset-v1" },
  "checkpoint_version": { "id": "2222…", "artifact": "distilbert-sentiment", "version": 1, "s3_version_id": "SIMULATED-checkpoint-v1" },
  "metrics": { "f1": 0.91, "accuracy": 0.93 },
  "created_by": "member-demo",
  "created_at": "2026-12-20T10:15:00Z"
}
```

`POST /artifact-versions`

```json
{ "kind": "dataset", "name": "sentiment-reviews", "filename": "reviews.csv", "size_bytes": 20480, "sha256": "9f86d08…" }
```

`201 Created`

```json
{ "id": "…", "version": 2, "status": "pending", "upload_url": "https://…", "expires_in": 900 }
```

`POST /artifact-versions/{id}/commit`

```json
{ "s3_version_id": "value of the x-amz-version-id header returned by the PUT" }
```

### Errors

| Status | When |
|---|---|
| 400 | Malformed request |
| 401 | Missing or invalid bearer token (with `WWW-Authenticate: Bearer`) |
| 403 | Authenticated but not allowed, e.g. a member calling `POST /releases` |
| 404 | Unknown run, version or artifact |
| 409 | Wrong state, e.g. committing a failed version or using a pending version in a run |
| 422 | Validation failed (FastAPI default body) |

Error body: `{"detail": "human-readable message"}`.

## Authentication (APP-00)

- Header `Authorization: Bearer <token>` on every endpoint except `/health`; missing or unknown token → `401` with `WWW-Authenticate: Bearer`.
- A token maps to one row in `users` (`member` or `lead`); only `SHA-256(token)` is stored, never the token.
- At start-up the API upserts `lead-demo` from `SEED_LEAD_TOKEN` and `member-demo` from `SEED_MEMBER_TOKEN`. Changing a value in `.env` and restarting the API rotates that token.
- `POST /releases`, `GET /team` and `GET /activity` additionally require the `lead` role (`403` for a member). Members upload, log runs and read every artifact, run and release; the lead also decides the release and oversees the team.

## Upload protocol (Workflow 1)

1. `POST /artifact-versions` with `kind`, `name`, `filename`, `size_bytes`, `sha256` → `201` with `upload_url` (presigned PUT, `expires_in` seconds).
2. Client: `curl -X PUT --upload-file <file> "<upload_url>"`, then read the `x-amz-version-id` response header.
3. `POST /artifact-versions/{id}/commit` with `{"s3_version_id": "<that header>"}`. The API checks that exact S3 version: it exists, its size matches, and its SHA-256 matches → `200 committed`; otherwise `409` and the version is stored as `failed` with the reason.

## Seed data for Milestone B

Fixed IDs keep the checkpoint demo repeatable. S3 fields are placeholders, and the demo says so.

| Record | ID | Values |
|---|---|---|
| Dataset artifact | `aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa` | `sentiment-reviews` |
| Dataset version | `11111111-1111-1111-1111-111111111111` | v1, committed, `s3_version_id = 'SIMULATED-dataset-v1'` |
| Checkpoint artifact | `bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb` | `distilbert-sentiment` |
| Checkpoint version | `22222222-2222-2222-2222-222222222222` | v1, committed, `s3_version_id = 'SIMULATED-checkpoint-v1'` |
| Users (from Milestone C) | — | `lead-demo` (lead), `member-demo` (member); tokens from `.env`, stored hashed |

## Configuration

Every setting comes from environment variables. `.env.example` (Arsany, B-04) lists them all with placeholders. **There are no AWS access key variables**: on EC2 boto3 uses the instance profile; locally it uses the temporary Learner Lab credentials in `~/.aws/credentials`.

| Variable | Used by | Placeholder | Notes |
|---|---|---|---|
| `POSTGRES_USER` | db, api | `locker` | |
| `POSTGRES_PASSWORD` | db, api | `change-me` | Secret, `.env` only |
| `POSTGRES_DB` | db, api | `locker` | |
| `DATABASE_URL` | api | `postgresql://locker:change-me@db:5432/locker` | Host `db` is the Compose service name |
| `PG_DATA_DIR` | compose | `pgdata` locally, `/data/postgres` on EC2 | Bind-mount source for PostgreSQL files |
| `AWS_REGION` | api | `us-east-1` | |
| `S3_BUCKET` | api | `tml-artifacts-<account-id>` | |
| `PRESIGN_EXPIRY_SECONDS` | api | `900` | 15 minutes |
| `SITE_ADDRESS` | proxy | `localhost` | DNS name on EC2 |
| `SEED_LEAD_TOKEN`, `SEED_MEMBER_TOKEN` | api seed | `change-me-lead`, `change-me-member` | Demo users only |
| `LOG_LEVEL` | api | `info` | |

## Change log

| Version | Date | Change | By |
|---|---|---|---|
| 0.1 | 2026-12-17 | Initial draft from the Milestone A proposal | Project setup |
| 1.0 | 2026-12-17 | Frozen for B-01: run responses include each version's `s3_version_id` (traceability); metric name and value rules; `sha256` format check; `created_by` on runs is nullable until APP-00 lands | Ahmed |
| 1.1 | 2026-12-17 | APP-02a: `/runs` requires a bearer token and sets `created_by`; `GET /runs` paging; metric rules enforced with 422; 422 bodies no longer echo the rejected input; indexes in `db/init/003_runs_indexes.sql`; trace query in `db/queries/trace.sql` | Ahmed |
| 1.2 | 2026-12-17 | Authentication section, upload protocol; implemented APP-00, APP-01a/b, APP-02b | Yasseen |
| 1.3 | 2026-12-20 | Web dashboard at `/`; lead-only `GET /team` and `GET /activity` | Yasseen |
