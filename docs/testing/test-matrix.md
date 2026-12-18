# Test matrix

**Owner:** Soha Hossam Eldin · **Issues:** B-06, CORE-06, APP-02c

The brief accepts a feature only if we can explain it, show evidence and reproduce it. For every test we record the **goal, inputs and steps, expected output, actual result, pass or fail, date and an evidence link**.

Deployment under test: `tml-app` (`i-0823d6268542e125a`, t3.small, us-east-1a) in `tml-vpc`, public IP `54.161.56.181` on 2026-12-17, served at `https://54-161-56-181.sslip.io` (Let's Encrypt certificate).

Status key: ⬜ not run · 🟡 partial · ✅ pass · ❌ fail · 🔒 blocked by lab (alternative approved)

## Summary

| ID | Test | Status | Last run | Evidence |
|---|---|---|---|---|
| T1 | Reachability: a user completes a meaningful workflow through the EC2 endpoint | ✅ | 2026-12-17 | [T1/](../evidence/T1/) |
| T2 | Container cooperation: services communicate; status, logs and health check | ✅ | 2026-12-17 | [T2/](../evidence/T2/) |
| T3 | Persistence: a saved record survives container recreation and an EC2 stop/start | ✅ | 2026-12-18 | [T3/](../evidence/T3/) |
| T4 | Storage protection: S3 version history and controlled access | ✅ | 2026-12-17 | [T4/](../evidence/T4/) |
| T5 | Recovery: EBS snapshot restored to a new volume and verified | ✅ | 2026-12-17 | [T5/](../evidence/T5/) |
| T6 | Security: one allowed and two blocked network paths, IAM allowed and denied | ✅ | 2026-12-17 | [T6/](../evidence/T6/) |
| T7 | Automation: AWS CLI operations and reusable scripts | ✅ | 2026-12-17 | [T7/](../evidence/T7/) |
| T8 | Operational failure: diagnose an unhealthy dependency and recover | ✅ | 2026-12-17 | [T8/](../evidence/T8/) |

Supporting checks: 55 automated API tests pass against PostgreSQL 16 and moto S3 ([output](../evidence/tests/2026-12-17_pytest-full-suite_yasseen.txt)); the end-to-end script passed locally before the AWS run ([output](../evidence/tests/2026-12-17_e2e-workflows-local_yasseen.txt)).

## Detailed records

### T1 · Reachability

| Field | Value |
|---|---|
| Goal | A user reaches the deployed application on EC2 over HTTPS and completes both workflows end to end |
| Inputs and steps | On the EC2 host: `set -a; . ./.env; set +a; BASE_URL=https://$SITE_ADDRESS MEMBER_TOKEN=$SEED_MEMBER_TOKEN LEAD_TOKEN=$SEED_LEAD_TOKEN bash tests/smoke/workflows.sh`. From the laptop: `curl https://54-161-56-181.sslip.io/health` |
| Expected output | Every check PASS; `/health` 200 from the internet with a valid certificate |
| Actual result | `RESULT: all checks passed` (29 checks: tokens, 2 versions uploaded to S3 and committed, exact old version downloaded byte for byte, restore, tampered upload refused, runs, leaderboard isolation, 403 for a member, 201 for the lead). From the laptop: `{"status":"ok"}`, HTTP 200, TLS verify 0 (certificate `CN=54-161-56-181.sslip.io`, issuer Let's Encrypt) |
| Result | ✅ |
| Date | 2026-12-17 |
| Evidence | [e2e-workflows-on-ec2](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) · [probe and certificate](../evidence/T6/2026-12-17_sg-probe-after-deploy_yasseen.txt) |
| Trace check | Optional repeat that also traces the run to S3: [`t1_workflow.py`](../evidence/T1/t1_workflow.py) with a member token, then `db/queries/trace.sql` and `aws s3api list-object-versions` ([steps](../evidence/T1/README.md)); local rehearsal with S3 simulated by moto: [output](../evidence/T1/2026-12-17_local-rehearsal_ahmed.txt) |

### T2 · Container cooperation

| Field | Value |
|---|---|
| Goal | `proxy` → `api` → `db` communicate over the Compose networks; status, logs and health checks are shown |
| Inputs and steps | `bash infra/ec2/deploy.sh`; `docker compose ps && docker compose logs --tail 15 api` |
| Expected output | Three containers healthy; only the proxy publishes ports; API log shows requests arriving through Caddy |
| Actual result | `api`, `db`, `proxy` all **healthy**; ports only on `proxy` (80, 443); `db` shows no port; API log lists the workflow requests (`POST /runs 201`, `POST /releases 403` then `201`) and the health probes. The Milestone B stack was checked locally by Arsany |
| Result | ✅ |
| Date | 2026-12-17 |
| Evidence | [deploy-on-ec2](../evidence/T2/2026-12-17_deploy-on-ec2_yasseen.png) · [compose-ps-logs-ec2](../evidence/T2/2026-12-17_compose-ps-logs-ec2_yasseen.png) · [local check](../evidence/milestone-b/compose-integration.md) · local (Arsany): [merged-stack checks](../evidence/T2/2026-12-17_merged-stack-checks-local_arsany.txt), [stack.sh](../evidence/T2/2026-12-17_stack-checks-fake-host_arsany.txt) |

### T3 · Persistence

| Field | Value |
|---|---|
| Goal | Saved records survive container recreation and an EC2 stop/start because PostgreSQL files live on the EBS volume (`/data/postgres`), and the stack returns on its own |
| Inputs and steps | (a) `select count(*) from runs;` → `docker compose up -d --force-recreate` → same query. (b) Console: Instance state → Stop, then Start; open `https://<new-ip>.sslip.io/health` and `/docs` without touching the server |
| Expected output | Same count before and after; after the restart the app answers on the new IP with no manual step |
| Actual result | (a) 3 runs before, 3 after all three containers were recreated. (b) Public IP changed from `54.161.56.181` to `100.30.214.72`; `model-locker.service` pointed Caddy at `100-30-214-72.sslip.io`, `/health` returned `{"status":"ok"}` (the health check queries the database on the EBS volume) and the API docs loaded over HTTPS |
| Result | ✅ |
| Date | 2026-12-17 (a), 2026-12-18 (b) |
| Evidence | [recreate-keeps-data](../evidence/T3/2026-12-17_recreate-keeps-data_yasseen.png) · [stop with old IP](../evidence/T3/2026-12-18_stop-instance-old-ip_yasseen.png) · [started with new IP](../evidence/T3/2026-12-18_started-new-ip_yasseen.png) · [health on new IP](../evidence/T3/2026-12-18_health-after-restart-new-ip_yasseen.png) · [API docs on new IP](../evidence/T3/2026-12-18_api-docs-after-restart_yasseen.png) · local (Arsany): [recreation](../evidence/T3/2026-12-17_recreate-persistence-local_arsany.txt), [reboot scenarios](../evidence/T3/2026-12-17_reboot-scenarios-fake-host_arsany.txt) |

### T4 · Storage protection

| Field | Value |
|---|---|
| Goal | Two versions of the same object exist; the older one is retrieved through a presigned URL; anonymous access is denied |
| Inputs and steps | `bash infra/storage/s3-setup.sh` (CloudShell); Workflow 1 part of `tests/smoke/workflows.sh` on EC2 |
| Expected output | Versioning Enabled, SSE-S3, Block Public Access on; two S3 VersionIds for one key; v1 download matches v1; unsigned request 403 |
| Actual result | Versioning `Enabled`, encryption `AES256`, public access block `True True True True`; v1 and v2 share key `artifacts/dataset/…/reviews.csv` with two different VersionIds; the 15-minute link returned v1 byte for byte (SHA-256 `60d100da…f628`); the same URL without a signature returned **403**; restore produced v3 with history `[3, 2, 1]` |
| Result | ✅ |
| Date | 2026-12-17 |
| Evidence | [s3-setup](../evidence/T4/2026-12-17_s3-setup-cloudshell_yasseen.png) · [versioning in the console](../evidence/T4/2026-12-17_s3-versioning-console-ebs-attach_yasseen.png) · [e2e run](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) |

### T5 · Recovery

| Field | Value |
|---|---|
| Goal | A snapshot of the data volume is restored to a new volume and a known file and record are verified on it |
| Inputs and steps | `bash infra/storage/snapshot-restore-test.sh` on EC2: stop `db`, snapshot `tml-data`, start `db`, new volume from the snapshot, mount read-only (`ro,nouuid`), compare marker file, read the latest run with a throw-away PostgreSQL, delete the test volume |
| Expected output | Marker identical; latest run identical; `RESULT: … restored … and verified` |
| Actual result | Snapshot `snap-013ecdd388fe9f7f6` (10 GiB, completed) → volume `vol-0196541440351b93e` as `/dev/nvme2n1`; marker file identical; latest run `0541ce9a… C-20261217212112` found in the restored copy; test volume deleted; snapshot kept as the backup |
| Result | ✅ |
| Date | 2026-12-17 |
| Evidence | [snapshot-restore-verified](../evidence/T5/2026-12-17_snapshot-restore-verified_yasseen.png) |

### T6 · Security

| # | Path | Command | Expected | Actual | Result |
|---|---|---|---|---|---|
| 1 | Allowed: internet → HTTPS 443 → Caddy → API | `curl https://54-161-56-181.sslip.io/health` | 200, valid certificate | `{"status":"ok"}`, 200, TLS verify 0 | ✅ |
| 2 | Allowed: SSH from an authorized `/32` (Learner Lab terminal) | `ssh -i ~/.ssh/labsuser.pem ec2-user@54.161.56.181` | Login | Logged in | ✅ |
| 3 | Allowed: `api` → `db` on the internal network | workflow requests, `docker compose ps` | Connected | All DB-backed requests succeed | ✅ |
| 4 | Blocked: internet → PostgreSQL 5432 | `python infra/network/probe-ports.py 54.161.56.181` | Timeout | Timeout (6 s) | ✅ |
| 5 | Blocked: internet → API port 8000 directly | same | Timeout | Timeout (6 s) | ✅ |
| 6 | Blocked: SSH from a source outside the team list | same, from the laptop | Timeout | Timeout (6 s) | ✅ |
| 7 | IAM allowed: the instance role reads S3 and EC2 | `bash scripts/status.sh` on EC2 (LabRole) | Resource details | Instance, volumes, snapshot and bucket settings read | ✅ |
| 7b | IAM: the instance still acts as LabRole after a stop/start (no keys) | `aws sts get-caller-identity --query Arn` on EC2, 2026-12-18 | `assumed-role/LabRole/…` | `arn:aws:sts::607799084840:assumed-role/LabRole/i-0823d6268542e125a` ([screenshot](../evidence/T6/2026-12-18_labrole-identity-after-restart_yasseen.png)) | ✅ |
| 8 | IAM denied: the instance role creates a user | `aws iam create-user --user-name tml-denied-test` | `AccessDenied` | `AccessDenied … assumed-role/LabRole/i-0823… is not authorized to perform: iam:CreateUser` | ✅ |

Date: 2026-12-17 · Evidence: [probe before deploy](../evidence/T6/2026-12-17_sg-boundary-probe_yasseen.txt) · [probe after deploy](../evidence/T6/2026-12-17_sg-probe-after-deploy_yasseen.txt) · [IAM denial](../evidence/T7/2026-12-17_iam-denied-status-reconcile_yasseen.png) · [SSH](../evidence/milestone-b/2026-12-17_ec2-ssh-docker_yasseen.png) · [network.md](../infrastructure/network.md#verification-t6)

### T7 · Automation

| Field | Value |
|---|---|
| Goal | At least three AWS CLI operations across two or more services, and reusable scripts that run with documented inputs |
| Inputs and steps | `bash scripts/status.sh` (EC2 describe-instances and describe-instance-status, EBS describe-volumes and describe-snapshots, S3 head-bucket, get-bucket-versioning, get-bucket-encryption, get-public-access-block, list-object-versions); `bash scripts/reconcile-s3-db.sh` (S3 list-object-versions vs PostgreSQL); `infra/network/create-network.sh`, `infra/storage/s3-setup.sh`, `ebs-create-attach.sh`, `snapshot-restore-test.sh` |
| Expected output | `RESULT: healthy`; reconciliation reports orphans and missing records without deleting anything |
| Actual result | `RESULT: healthy` (instance running, checks ok, IMDSv2 required, two gp3 volumes, latest snapshot completed, bucket versioned, encrypted and private, 5 object versions). Reconciliation found **1 orphan**: the tampered upload from the e2e test (an S3 version whose record is `failed`), exactly what the check exists to surface; nothing deleted |
| Result | ✅ |
| Date | 2026-12-17 |
| Evidence | [status and reconcile](../evidence/T7/2026-12-17_iam-denied-status-reconcile_yasseen.png) |

### T8 · Operational failure

| Field | Value |
|---|---|
| Goal | A realistic failure is detected, diagnosed from status and logs, recovered and rechecked |
| Scenario | The database container stops (`docker compose stop db`) while the stack is serving traffic |
| Detection | `https://…/health` returns **503** `{"status":"unavailable","detail":"database unreachable"}` through Caddy |
| Diagnosis | `docker compose ps` shows `db` missing; `docker compose logs api` shows `psycopg.pool error connecting … Name or service not known` (the `db` host is gone from the network) |
| Recovery | `docker compose start db` |
| Recheck | `db` healthy; `/health` returns `{"status":"ok"}` |
| Recovery time (measured) | under 40 s from `start db` to a healthy API |
| Result | ✅ |
| Date | 2026-12-17 |
| Evidence | [failure-drill-db-stop](../evidence/T8/2026-12-17_failure-drill-db-stop_yasseen.png) · local rehearsal (Arsany): [summary](../evidence/T8/local-drill.md) |

## Workflow tests (APP-02c)

| Case | Expected | Automated test | On EC2 |
|---|---|---|---|
| Run referencing a pending or failed version | `409`, nothing stored | ✅ `test_runs`, `test_artifacts` | ✅ |
| Higher score on another dataset version | Not in this dataset version's leaderboard | ✅ `test_leaderboard` | ✅ |
| Member calls `POST /releases` | `403`, no release created | ✅ | ✅ |
| Lead promotes the top run | `201`, release holds the exact checkpoint version | ✅ | ✅ |
| Request without a token | `401` | ✅ | ✅ |
