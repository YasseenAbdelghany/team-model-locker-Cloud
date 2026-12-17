# Operations runbook

**Requirements:** R7, R8 · **Tests:** T7, T8 · **Issue:** CORE-05 (#13)

Everything here was run on the deployment on 2026-12-17. Commands run in **CloudShell** (AWS side) or in **Session Manager** on `tml-app` after `sudo su - ec2-user` (host side).

## Start of a lab session

| # | Step | Where | Command | Expected |
|---|---|---|---|---|
| 1 | Start the Learner Lab; wait for the green dot | Lab page | Start Lab | Credit shown at the top (log it in the [cost estimate](cost-estimate.md#credit-log)) |
| 2 | The lab starts `tml-app` automatically | Console | EC2 → Instances | `Running`, 3/3 checks passed |
| 3 | The stack starts by itself | — | `model-locker.service` runs `refresh-site-address.sh`, then `docker compose up -d` | — |
| 4 | Check everything | CloudShell | `cd ~/team-model-locker-Cloud && git pull && bash scripts/status.sh` | `RESULT: healthy` and the new public IP |
| 5 | Open the app | Browser | `https://<new-ip-with-dashes>.sslip.io/health` | `{"status":"ok"}` (first request may take ~30 s while Caddy gets the certificate) |
| 6 | Log the IP | Repo | add a row to the IP log in [ec2.md](../infrastructure/ec2.md#public-ip-log) | — |

To keep working past 4 hours, press **Start Lab** again before the timer reaches 0:00.

## Deploy a new version

```bash
sudo su - ec2-user
bash /opt/team-model-locker/infra/ec2/deploy.sh     # pulls main, rebuilds, waits for health
```

## End of a lab session

1. Commit and push any evidence or script changes.
2. **EC2 → tml-app → Instance state → Stop** (the lab also stops it when the session ends).
3. Note the remaining credit.

## Health checks

| What | Command | Healthy |
|---|---|---|
| AWS resources | `bash scripts/status.sh` | `RESULT: healthy` |
| Containers | `docker compose ps` | `api`, `db`, `proxy` all `(healthy)` |
| API through the proxy | `curl -s https://$SITE_ADDRESS/health` | `{"status":"ok"}` |
| Logs | `docker compose logs --tail 50 api` (or `db`, `proxy`) | requests, no repeated errors |
| Resources | `docker stats --no-stream` | memory well under the 2 GiB of a t3.small |
| S3 vs database | `bash scripts/reconcile-s3-db.sh` | `RESULT: consistent` (orphans from tests are expected and reported, never deleted) |
| EC2 metrics | Console → EC2 → tml-app → Monitoring (CloudWatch is allowed in our lab) | CPU and status checks normal |

## Failure scenarios and fixes

| Symptom | Likely cause | Diagnose | Fix |
|---|---|---|---|
| `/health` returns 503 `database unreachable` | `db` container stopped or crashed | `docker compose ps`; `docker compose logs api` shows `psycopg.pool error connecting … Name or service not known` | `docker compose start db`; healthy again in under 40 s ([T8 drill](../evidence/T8/2026-12-17_failure-drill-db-stop_yasseen.png)) |
| Browser cannot reach the app after a restart | New public IP; old sslip.io name | `bash scripts/status.sh` shows the new IP | Use `https://<new-ip-with-dashes>.sslip.io`; the unit already updated Caddy |
| Caddy has no certificate | DNS name not yet pointing at the instance, port 80/443 closed, or CA rate limit | `docker compose logs proxy` | Fix the SG or wait; the `caddy_data` volume keeps certificates across recreation |
| `api` unhealthy right after deploy | Database still initialising, or wrong `POSTGRES_*` in `.env` | `docker compose logs api db` | Wait for `db` healthy; fix `.env` and `docker compose up -d` |
| `db` will not start: directory not empty | PostgreSQL pointed at the mount root (holds `lost+found`) | `docker compose logs db` | `PG_DATA_DIR=/data/postgres` (already the default from `deploy.sh`) |
| Schema change not applied | Init scripts run only on an empty data directory | `docker compose exec db psql -U locker -d locker -c '\dt'` | Apply the new numbered SQL file with `psql`; never wipe EC2 data |
| `/data` missing after a reboot | Volume detached or not in `/etc/fstab` | `lsblk`, `findmnt /data` | `sudo bash infra/storage/ebs-mount.sh` (mounts by UUID, never reformats) |

## Incidents met during the project

| Date | What happened | Cause | Fix |
|---|---|---|---|
| 2026-12-17 | AWS commands in the Learner Lab terminal answered as `assumed-role/runserver` | That terminal runs on the lab platform's own server, not in our account | Run every AWS script in CloudShell; check `aws sts get-caller-identity` shows `voclabs` first |
| 2026-12-17 | `git clone` failed in the Learner Lab terminal (`protocol error: expected sha/ref`) | Old git on the lab platform server | Clone in CloudShell or on the instance instead |
| 2026-12-17 | The Learner Lab terminal stopped accepting input during SSH | Hung SSH session | Connect with Session Manager (EC2 → Connect), which needs no SSH and works through LabRole |
| 2026-12-17 | `model-locker.service` failed when first enabled | `compose.yaml` was not deployed yet | Enabled again by `deploy.sh` after the stack existed; works at boot |
| 2026-12-17 | A placeholder line was appended to `authorized_keys` | The example command was pasted as is | Removed with `sed -i '/AAAA\.\.\./d' ~/.ssh/authorized_keys` |
| 2026-12-17 | Reconciliation reported one orphan | The deliberately tampered upload of the end-to-end test: its record is `failed`, the S3 version stays | Expected; the report-only script exists to surface exactly this |
