# Risk register

**Requirement:** R8 · **Issues:** B-05 (#7), CORE-05 (#13)

Likelihood and impact: L (low), M (medium), H (high). Status as of 2026-12-17.

| ID | Risk or lab restriction | L | I | Mitigation | Status |
|---|---|:-:|:-:|---|---|
| R01 | New public IP after every lab restart breaks the URL | H | M | `refresh-site-address.sh` runs before every start and points Caddy at `<ip>.sslip.io`; IP logged in ec2.md | Mitigated, tested by stop/start on 2026-12-18 |
| R02 | 4-hour sessions stop the instance mid-work | H | M | Stack returns by itself (systemd + restart policies); press Start Lab to extend; all work in Git | Mitigated |
| R03 | IAM users, roles and policies cannot be created | H | M | LabInstanceProfile (LabRole) on the instance; IAM matrix and `iam:CreateUser` denial test | Accepted, documented |
| R04 | Presigned URLs stop working when the signing credentials expire | M | L | 15-minute expiry, generated on demand by the API | Mitigated |
| R05 | Lab credit runs out and the account is disabled with all data | L | H | ≈ $4.24/month estimate, stop the instance when idle, lifecycle rules, credit log | Monitored |
| R06 | Database init scripts run only on an empty data directory | M | M | Schema changes ship as numbered SQL files applied with `psql`; never wipe EC2 data | Mitigated |
| R07 | Certificate rate limits if Caddy re-issues on every recreation | M | M | `caddy_data` volume persists certificates | Mitigated |
| R08 | File in S3 without a committed record (orphan) | M | L | Pending → committed lifecycle; report-only `reconcile-s3-db.sh` lists orphans | Mitigated, demonstrated |
| R09 | Tampered or partial upload accepted as a real version | M | H | API re-reads the exact S3 version and checks size and SHA-256 before committing | Mitigated, tested (409, `failed`) |
| R10 | Database exposed to the internet | L | H | No port published, internal Compose network, no SG rule for 5432 | Mitigated, tested (timeout) |
| R11 | Secrets leaked through Git or screenshots | M | H | `.env` generated on the host (chmod 600, ignored by Git), tokens stored hashed, screenshots cropped | Mitigated |
| R12 | AWS commands run against the wrong account (Learner Lab terminal = `runserver` role) | M | M | Scripts run in CloudShell; `aws sts get-caller-identity` checked first | Mitigated (incident logged) |
| R13 | Snapshot restore blocked by the lab | L | M | Tested early: restore to a new volume works with LabRole | Closed |
| R14 | Free DNS (sslip.io) or Let's Encrypt unavailable during the demo | L | M | Fallback: plain HTTP on port 80 or recorded evidence; certificate valid until 2027-03-17 | Accepted |
| R15 | Single EC2 instance is a single point of failure | M | M | Restart policies, systemd, EBS snapshots; documented as an MVP limitation (no multi-AZ) | Accepted |
