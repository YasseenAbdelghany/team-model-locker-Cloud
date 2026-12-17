# Storage: S3 for artifacts, EBS for the database

**Requirements:** R4, R5 · **Tests:** T3, T4, T5 · **Issues:** B-03 (#5), CORE-03 (#11), APP-01 (#16)

## What lives where

| Data | Store | Why |
|---|---|---|
| Dataset and checkpoint **bytes** | S3 bucket `tml-artifacts-607799084840` | Written once, versioned, shared by short-lived link, durable without managing disks, no size planning |
| **Records**: users, artifacts, versions, runs, metrics, releases | PostgreSQL 16 on the EBS volume `tml-data` (`/data/postgres`) | Small, relational, joined for leaderboards, needs transactions and a block device that outlives containers |
| Caddy certificates | Docker named volume `caddy_data` on the root volume | Survives container recreation, so certificates are not re-issued |
| OS, Docker images, logs | Root volume `tml-root` (16 GiB gp3) | Rebuildable from Git and the AMI |

## S3 bucket

Created with [s3-setup.sh](../../infra/storage/s3-setup.sh) on 2026-12-17.

| Setting | Value | Why |
|---|---|---|
| Region | us-east-1 | Same region as the instance; S3 traffic goes through the free gateway endpoint |
| Versioning | **Enabled** | Uploading `best.ckpt` again creates a new version instead of overwriting the old one |
| Block Public Access | all four **on** | Nothing in the bucket can be made public by mistake |
| Default encryption | **SSE-S3 (AES256)** | Encryption at rest with no key management |
| Lifecycle | noncurrent versions expire after 30 days; incomplete multipart uploads abort after 1 day | Keeps the lab budget safe; long enough for the demo and grading |
| Tags | `Project=team-model-locker`, `Owner=Yasseen` | Cleanup and cost tracking |
| Key layout | `artifacts/<kind>/<artifact_id>/<filename>` | The same artifact file always uses the same key, so its versions stack |

**Controlled access.** The API signs URLs with LabRole credentials: a PUT for one key and a GET for one exact `VersionId`, each valid 15 minutes. The same object URL without a signature returns **403** ([T4](../testing/test-matrix.md#t4--storage-protection)).

**Integrity.** The client declares size and SHA-256; after the PUT the API reads back that exact version and hashes it. A mismatch stores the version as `failed`, and it can never be used in a run, downloaded or restored. The reconciliation script lists S3 versions without a committed record, such as that failed upload ([T7](../testing/test-matrix.md#t7--automation)).

## EBS data volume

Created with [ebs-create-attach.sh](../../infra/storage/ebs-create-attach.sh) and mounted with [ebs-mount.sh](../../infra/storage/ebs-mount.sh).

| Setting | Value |
|---|---|
| Volume | `tml-data` `vol-02b264d55ff5097ad`, 10 GiB gp3, us-east-1a (the instance's AZ) |
| Attachment | `/dev/sdf`, seen inside the instance as `/dev/nvme1n1` (Nitro) |
| Filesystem | XFS, formatted only because it was empty; the script refuses to format a disk that holds a filesystem |
| Mount | `/data`, in `/etc/fstab` by **UUID** with `nofail`, so it returns after every reboot even if device names change |
| PostgreSQL | `PG_DATA_DIR=/data/postgres` bind-mounted to `/var/lib/postgresql/data` (a subdirectory because the mount root holds `lost+found`) |

### Container storage vs Docker volume vs EBS

| Kind | Where the bytes live | Lifetime | Used here for |
|---|---|---|---|
| Container writable layer | Inside the container's overlay on the root volume | Deleted when the container is recreated | Nothing that matters |
| Docker named volume | `/var/lib/docker/volumes/…` on the root volume | Survives recreation; gone if the instance or root volume is lost | Caddy certificates; PostgreSQL in local development (`pgdata`) |
| Bind mount on EBS | A separate EBS volume mounted at `/data` | Survives recreation, reboots and instance replacement; can be snapshotted and attached elsewhere | PostgreSQL files on EC2 |

## Persistence check (T3)

[t3-persistence-check.sh](../../infra/storage/t3-persistence-check.sh) checks at record level the two events that must not lose data (the stop/start run in the test matrix checks `/health`, which proves the database answers but not that a given record is still there). `before` notes the newest run, recreates every container with `docker compose up -d --force-recreate` and reads the run again. After the instance is stopped and started (the systemd unit starts the stack once `/data` is mounted), `after` reads the same run again. Both phases append to `docs/evidence/T3/<date>_stop-start_ahmed.txt` with the boot time, the `/data` mount source and the run count, so the file shows a different boot time and the same record.

## Backup and restore

[snapshot-restore-test.sh](../../infra/storage/snapshot-restore-test.sh) stops the database for a consistent snapshot (seconds), restarts it, waits for the snapshot, creates a **new** volume from it, mounts it read-only with `-o ro,nouuid` (a clone of a mounted XFS filesystem has the same UUID), verifies the marker file and the latest run with a throw-away PostgreSQL, then deletes the test volume and keeps the snapshot.

Result on 2026-12-17: snapshot `snap-013ecdd388fe9f7f6` restored to `vol-0196541440351b93e`, marker identical, latest run found ([T5](../testing/test-matrix.md#t5--recovery)).
