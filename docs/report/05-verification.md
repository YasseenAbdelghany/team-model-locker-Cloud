# 5 · Verification and recovery

Every test was run on the EC2 deployment on 2026-12-17 and recorded with goal, steps, expected and actual results, date and evidence in the [test matrix](../testing/test-matrix.md). Before the AWS run, 55 automated API tests passed against PostgreSQL 16 and an in-memory S3, and the end-to-end script passed locally, so failures on AWS could only come from the infrastructure.

## 5.1 Results

| Test | What was shown | Measured result |
|---|---|---|
| T1 Reachability | Both workflows through `https://54-161-56-181.sslip.io` | 29/29 end-to-end checks passed; `/health` 200 from the internet with a valid Let's Encrypt certificate |
| T2 Container cooperation | `proxy → api → db` | All three containers healthy; ports only on the proxy; API log shows the workflow requests |
| T3 Persistence | Recreate all containers; stop and start the instance | 3 runs before and after recreation; after stop/start the app answered on the new IP `100.30.214.72` with no manual step |
| T4 Storage protection | S3 versions and controlled access | Two VersionIds on one key; old version downloaded byte for byte (SHA-256 match); unsigned request 403 |
| T5 Recovery | Snapshot → new volume → verify | `snap-013ecdd388fe9f7f6` restored; marker file and latest run identical |
| T6 Security | Network paths and IAM | HTTPS allowed; 5432, 8000 and SSH from an unauthorized source time out; `iam:CreateUser` denied |
| T7 Automation | CLI scripts | `status.sh` healthy; reconciliation report produced |
| T8 Operational failure | Database stopped under load | 503 detected, cause read from logs, healthy again in under 40 s |

## 5.2 What the failure and recovery tests taught us

- **A blocked port is silent.** Ports 5432 and 8000 *time out* (the security group drops the packet), while 80 and 443 before deployment were *refused* by the host. The difference is how we proved which layer was doing the blocking.
- **Health checks have a delay.** During the database outage the API's own Docker health status still showed `healthy` for about 50 s (5 retries × 10 s), but `/health` returned 503 immediately because it queries the database on every call. Detection therefore relies on the endpoint, and the container status follows.
- **Integrity checks produce orphans on purpose.** The tampered upload was rejected and stored as `failed`, but its bytes remain in S3 as a version. The reconciliation script reported exactly that object, which is why it exists and why it never deletes anything.
- **Boot order matters as much as the data volume.** A deploy rehearsal by Arsany showed that Docker restarts `restart: unless-stopped` containers by itself at boot, possibly before `/data` is mounted, which would let PostgreSQL start an empty cluster on the root disk. `deploy.sh` now installs a `docker.service` drop-in with `RequiresMountsFor=/data` and starts (not only enables) `model-locker.service`; the EC2 run printed `active` and `RequiresMountsFor=/data`.
- **A consistent snapshot needs a short pause.** The restore script stops the database for the few seconds `create-snapshot` needs to start, then restarts it while the snapshot completes in the background. The clone is mounted with `-o ro,nouuid` because it carries the same XFS UUID as the live volume.

## 5.3 Limitations

- **One instance, one AZ.** A host or AZ failure stops the service until the instance returns; recovery is by restart, EBS snapshot and redeployment from Git, not by failover.
- **LabRole is broader than needed.** The lab does not allow a least-privilege role; the IAM matrix documents the minimum a production policy would grant.
- **Free DNS name.** `sslip.io` changes with the IP every session and depends on a third-party resolver; a real deployment would use a registered domain and an Elastic IP.
- **Checksum by re-reading.** Verifying uploads by streaming them back is fine for the MVP's small files; large files would use S3's own checksum headers on upload instead.
- **Synthetic data and small files only**, as stated in the scope.
