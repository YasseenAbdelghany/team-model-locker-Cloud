# Test matrix

**Owner:** Soha Hossam Eldin · **Issues:** B-06, CORE-06, APP-02c

The brief accepts a feature only if we can explain it, show evidence and reproduce it. For every test we record the **goal, inputs and steps, expected output, actual result, pass or fail, date and an evidence link**. Screenshots alone do not prove integration, so link command output wherever possible.

Status key: ⬜ not run · 🟡 partial · ✅ pass · ❌ fail · 🔒 blocked by lab (alternative approved)

## Summary

| ID | Test | Owners with Soha | Status | Last run | Evidence |
|---|---|---|---|---|---|
| T1 | Reachability: a user completes a meaningful workflow through the EC2 endpoint | Yasseen, Ahmed, Arsany | ⬜ | | [T1/](../evidence/T1/) |
| T2 | Container cooperation: two services communicate; status, logs and health check | Arsany | 🟡 | 2026-12-17 | [T2/](../evidence/T2/) |
| T3 | Persistence: a saved record survives container recreation (and EC2 stop/start) | Muhammed, Arsany | 🟡 | 2026-12-17 (local recreation only) | [T3/](../evidence/T3/) |
| T4 | Storage protection: S3 version history and controlled access | Muhammed | ⬜ | | [T4/](../evidence/T4/) |
| T5 | Recovery: EBS snapshot and verified restore, or approved substitute | Muhammed | ⬜ | | [T5/](../evidence/T5/) |
| T6 | Security: one allowed and two blocked network paths, IAM allowed and denied | Yasseen, Muhammed | ⬜ | | [T6/](../evidence/T6/) |
| T7 | Automation: AWS CLI operations and a reusable script | Mostafa | ⬜ | | [T7/](../evidence/T7/) |
| T8 | Operational failure: diagnose a stopped or unhealthy container and recover | Arsany, Mostafa | ⬜ | 2026-12-17 (local rehearsal only) | [T8/](../evidence/T8/) |

## Detailed records

Copy the block for each run. Keep failed runs too: a failure that was diagnosed and fixed is good evidence.

### T1 · Reachability

| Field | Value |
|---|---|
| Goal | A user reaches the deployed application on EC2 and completes Workflow 1 or 2 end to end |
| Inputs and steps | |
| Expected output | |
| Actual result | |
| Result | ⬜ |
| Date | |
| Evidence | |

### T2 · Container cooperation

| Field | Value |
|---|---|
| Goal | `api` reaches `db` over the Compose network; `docker compose ps` shows both healthy; logs and the health check are shown |
| Inputs and steps | `cp .env.example .env`; `docker compose up -d --build`; `docker compose ps`; `curl localhost:8000/health`; `POST` then `GET /runs/<id>`; `docker compose down` then `up -d`; `docker compose stop db`, watch `ps`, then `start db` (local Docker Desktop, with `origin/feat/3-runs-api` merged on a throwaway branch) |
| Expected output | api and db healthy; health 200; run created and read back; same run after down/up; api unhealthy while db is stopped and healthy again after it returns |
| Actual result | As expected. api and db healthy; health 200; run created (201) and read (200); same run after `down`/`up`; `/health` 503 and api unhealthy about 62 s after `stop db`; healthy again 85 s after `start db`. Also checked with `feat/20-runs-validation`: 401 without or with a wrong token, 201 with a valid one, `003_runs_indexes.sql` applied to an existing volume without data loss. Re-run on the merged CORE-04 stack (`main` at `89e2198`): proxy, api and db healthy, only the proxy publishes ports, db has no route out, api runs as uid 10001. Local only: not yet run on EC2 |
| Result | 🟡 pass locally, EC2 run pending (CORE-04) |
| Date | 2026-12-17 |
| Evidence | [milestone-b/compose-integration.md](../evidence/milestone-b/compose-integration.md), [merged stack](../evidence/T2/2026-12-17_merged-stack-checks-local_arsany.txt), [T2/](../evidence/T2/) |

### T3 · Persistence

| Field | Value |
|---|---|
| Goal | A known record is still returned after `docker compose up -d --force-recreate` and after an EC2 stop/start |
| Inputs and steps | Local Docker Desktop: `POST /runs`, `docker compose restart api`, `docker compose up -d --force-recreate`, `GET /runs/<id>` after each |
| Expected output | The same JSON before and after; new container ids |
| Actual result | Identical JSON after both steps; the db container had a new id. EC2 stop/start and data on EBS: not run |
| Result | 🟡 recreation passes locally, EC2 run pending |
| Date | 2026-12-17 |
| Evidence | [T3/](../evidence/T3/2026-12-17_recreate-persistence-local_arsany.txt) |

### T4 · Storage protection

| Field | Value |
|---|---|
| Goal | Two versions of the same object exist; the older one is retrieved through a presigned URL or the role; anonymous access is denied |
| Inputs and steps | |
| Expected output | |
| Actual result | |
| Result | ⬜ |
| Date | |
| Evidence | |

### T5 · Recovery

| Field | Value |
|---|---|
| Goal | A snapshot of the data volume is restored to a new volume and a known file or record is verified on it |
| Inputs and steps | |
| Expected output | |
| Actual result | |
| Result | ⬜ |
| Date | |
| Evidence | |

### T6 · Security

| # | Path | Command | Expected | Actual | Result |
|---|---|---|---|---|---|
| 1 | Allowed: laptop → HTTPS 443 → Caddy → API | `curl -sS https://<domain>/health` | `200` | | ⬜ |
| 2 | Allowed: `api` → `db` on the internal network | `docker compose exec api …` | Connected | | ⬜ |
| 3 | Blocked: laptop → PostgreSQL 5432 | `nc -vz -w 5 <public-ip> 5432` | Timeout | | ⬜ |
| 4 | Blocked: laptop → API 8000 directly | `nc -vz -w 5 <public-ip> 8000` | Timeout | | ⬜ |
| 5 | Blocked: SSH from an unauthorized source | `ssh` from a source outside the team `/32` list | Timeout | | ⬜ |
| 6 | IAM allowed: instance role reads S3 | `aws s3api list-object-versions --bucket …` | Version list | | ⬜ |
| 7 | IAM denied: instance role creates a user | `aws iam create-user --user-name tml-denied-test` | `AccessDenied` | | ⬜ |

Date: · Evidence:

### T7 · Automation

| Field | Value |
|---|---|
| Goal | At least three AWS CLI operations across two or more services, and a reusable script that runs with its documented inputs |
| Inputs and steps | |
| Expected output | |
| Actual result | |
| Result | ⬜ |
| Date | |
| Evidence | |

### T8 · Operational failure

| Field | Value |
|---|---|
| Goal | A realistic failure is detected, diagnosed from status and logs, recovered and rechecked |
| Scenario | |
| Detection | |
| Diagnosis | |
| Recovery | |
| Recheck | |
| Recovery time (measured) | |
| Result | ⬜ graded drill on EC2 not run |
| Date | |
| Evidence | Local rehearsals only: [summary](../evidence/T8/local-drill.md), [raw output](../evidence/T8/2026-12-17_db-stopped-rehearsal-local_arsany.txt) |

## Workflow tests (APP-02c)

| Case | Expected | Result |
|---|---|---|
| Run referencing a pending or failed version | `409`, nothing stored | ⬜ |
| Higher score on another dataset version | Does not appear in this dataset version's leaderboard | ⬜ |
| Member calls `POST /releases` | `403`, no release created | ⬜ |
| Lead promotes the top run | `201`, release holds the exact checkpoint version | ⬜ |
| Request without a token | `401` | ⬜ |
