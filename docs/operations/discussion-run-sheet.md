# Discussion run sheet · Milestone C

How the 15-minute discussion covers every line of the **Project Discussion Rubric (10 points)**: what the graders look
for, the live command that shows it, who runs it and on which slide. Setup before the session:
[live-demo-setup.md](live-demo-setup.md) (preflight must print **READY**). Yasseen drives the keyboard; each presenter
says what is happening.

## 1 · Team criteria (6 points) · rubric line → live proof

### Live Deployment & Docker (2 pts)

*Excellent = live on EC2; full workflow works; 2+ containers with Compose, health check and logs; data survives container recreation.*

| Rubric item | Live proof | Who · slide |
|---|---|---|
| Live on EC2, full workflow | browser `https://<domain>/docs`, then `tests/smoke/workflows.sh` → **29/29** | Arsany · 14 |
| 2+ containers, Compose, health check | `docker compose ps` → db, api, mcp healthy, proxy up; only the proxy has ports | Arsany · 13 |
| Logs | `docker compose logs --tail 10 api` | Arsany · 13 |
| Data survives recreation | `bash infra/storage/t3-persistence-check.sh before` → notes the newest run, recreates **all** containers, finds the same run: `RESULT: recreate kept the record` | Arsany · 14 |

### Network Security & IAM (2 pts)

*Excellent = VPC, subnets and security groups explained correctly; 1 allowed + 2 blocked paths shown live; LabRole used with one allowed and one denied action.*

| Rubric item | Live proof | Who · slide |
|---|---|---|
| VPC, subnets, SG explained | console: VPC → Resource map; Security groups → `tml-web-sg` → Inbound rules | Yasseen · 9 |
| 1 allowed path | laptop: `python infra/network/probe-ports.py <public-ip>` → 443 **OPEN**, and `/health` in the browser | Yasseen · 10 |
| 2 blocked paths | the same probe → 5432 **TIMEOUT**, 8000 **TIMEOUT**, 22 **TIMEOUT** (the laptop is not in the SSH list) | Yasseen · 10 |
| LabRole allowed action | instance: `aws sts get-caller-identity` → `assumed-role/LabRole/…`; `aws s3api list-object-versions --bucket tml-artifacts-607799084840 --max-items 3` | Muhammed · 11 |
| LabRole denied action | instance: `aws iam create-user --user-name tml-denied-test` → **AccessDenied** | Muhammed · 11 |

### Storage, Recovery & Operations (2 pts)

*Excellent = EBS mounted + snapshot/restore; S3 versioning + presigned URL; CLI script runs; failure diagnosed and fixed; cost table + cleanup.*

| Rubric item | Live proof | Who · slide |
|---|---|---|
| EBS mounted | `findmnt /data && df -h /data && grep PG_DATA_DIR .env` | Muhammed · 12 |
| Snapshot and restore | run `bash infra/storage/snapshot-restore-test.sh` **30 minutes before** (it pauses the database and takes a few minutes); live: scroll its output to `RESULT: snapshot snap-… restored to a new volume and verified`, then `aws ec2 describe-snapshots --owner-ids self --query 'Snapshots[].[SnapshotId,State,StartTime]' --output table` | Muhammed · 12 |
| S3 versioning | the `list-object-versions` output above: several VersionIds on one key | Muhammed · 11–12 |
| Presigned URL | `workflows.sh` lines "download link for v1" (200), "downloaded old version matches v1 byte for byte" and "unsigned request to the same object is denied" (403) | Arsany · 14 |
| CLI script runs | CloudShell: `bash scripts/status.sh` → instance, volumes, snapshots, bucket healthy (exit 0) | Mostafa · 15 |
| Failure diagnosed and fixed | instance: `docker compose stop db` → `/health` 503 → `docker compose logs --tail 5 api` shows the lost connection → `docker compose start db` → `/health` ok | Mostafa · 15 |
| Cost table + cleanup | open [cost-estimate.md](cost-estimate.md) (≈ $4.24/month) and [cleanup-checklist.md](cleanup-checklist.md) on GitHub | Mostafa · 15 |

## 2 · Live order inside the 15 minutes

| Block | Presenter | Live, in this order | ≈ |
|---|---|---|---|
| 1 | Ahmed | (slides) problem → architecture → workflows → ADRs; optional: `https://<domain>/docs` | 3 min |
| 2 | Yasseen | VPC resource map → SG inbound rules → `probe-ports.py <ip>` (1 allowed, 3 blocked) | 2 min |
| 3 | Muhammed | `aws sts get-caller-identity` → `aws iam create-user …` (AccessDenied) → `list-object-versions` → `findmnt /data` → snapshot test output | 2 min |
| 4 | Arsany | `docker compose ps` → `logs --tail 10 api` → `workflows.sh` (29/29) → `t3-persistence-check.sh before` | 2.5 min |
| 5 | Mostafa | CloudShell `status.sh` → failure drill (stop db, 503, logs, start db, ok) → cost and cleanup pages | 1.5 min |
| 6 | Soha | test matrix → bonus: `curl` 401 → agent lead / member → Claude → Codex | 4 min |

Keep two Session Manager tabs open (one for the instance commands, one already showing the snapshot-test output), a
CloudShell tab for `status.sh`, and a laptop terminal for `probe-ports.py` and `curl`. If anything fails live, open the
matching item of Part II of the final report and explain it.

## 3 · Individual criteria (4 points, per student)

Each member must: explain their area **without help and show it live** (their block above), answer one question from
**another** area, diagnose a **"what if"** with the right tool, justify a design choice with a **source or a
measurement**, and have a contribution that **matches the log and commits**.

| Member | Own area, shown live | Likely "what if" → tool | Justification (source / measurement) | Contribution evidence |
|---|---|---|---|---|
| Ahmed | architecture, both workflows, ADRs | *A run points at a pending version?* → 409 from the API, `db/queries/trace.sql`; *We need to scale?* → vertical now, horizontal needs a shared DB (limitation) | ADR-001 (S3 docs), ADR-003 measured 1.71 GB → 250 MB | 12 commits: PRs #31 #32 #33 #44 #46, bonus code merged in #55 |
| Yasseen | VPC, SG, EC2, deployment, bonus on AWS | *Site down after a restart?* → new IP: `preflight.sh`, `systemctl status model-locker`; *Someone opens 5432?* → `probe-ports.py` would show OPEN; remove the rule | ADR-002: no NAT (≈ $0.045/h, AWS VPC pricing); probe timeouts measured | 27 commits: PRs #36 #37 #40 #41 #43 #45 #47–#49 #55–#59 |
| Muhammed | LabRole, IMDSv2, S3, EBS, snapshot | *Presigned link gives 403?* → expired (15 min) or session credentials ended: generate a new one; *`/data` not mounted at boot?* → `findmnt`, fstab `nofail`, Docker waits for `/data` | S3 for files vs EBS for the DB (ADR-001, S3 Versioning docs) | **0 commits:** see section 4 |
| Arsany | Dockerfile, Compose, Caddy, health, deploy | *API unhealthy?* → `docker compose ps`, `logs api`, db health; *Image too big?* → multi-stage | ADR-003: 204 → 194 MB, uid 10001 (measured on EC2); boot-order finding from his rehearsal | 8 commits: PRs #30 #38 #39 #42 |
| Mostafa | CLI scripts, monitoring, failure drill, cost | *status.sh fails?* → expired Learner Lab credentials: `aws sts get-caller-identity`; *Hidden charges?* → public IPv4, EBS while stopped, snapshots | cost table from the AWS pricing pages (us-east-1, 80 h/month); T8 recovery < 40 s measured | **0 commits:** see section 4 |
| Soha | test matrix T1–T8, evidence, bonus | *A test fails live?* → re-run, else show its evidence item; *`/mcp` returns 421 or 401?* → host allow-list / token: `preflight.sh` | why stateless Streamable HTTP (bonus guide, MCP spec); T1–T8 evidence | **0 commits:** see section 4 |

Everyone should also be able to answer: why the database is not reachable from the internet (two levels), why an
instance role instead of keys, what happens to data on a stop/start, and what the private subnet is for.

## 4 · Before the discussion: a verifiable contribution for every member

The rubric checks that each contribution **matches the log and commits**. Three members have no commits on `main` yet.
Each does one real task from their own GitHub account (accept the collaborator invite first), commits the output and
opens a PR:

| Member | Task (real, about 30 minutes) | Commit |
|---|---|---|
| Muhammed | Run `snapshot-restore-test.sh` and `aws s3api list-object-versions …` on the instance during the setup; write what each step proves | `docs/evidence/T5/<date>_snapshot-restore_muhammed.txt`, `docs/evidence/T4/<date>_s3-versions_muhammed.txt` |
| Mostafa | Run `status.sh` and `reconcile-s3-db.sh` in CloudShell; update the credit line in `cost-estimate.md` with today's Learner Lab figure | `docs/evidence/T7/<date>_status-reconcile_mostafa.txt`, `docs/operations/cost-estimate.md` |
| Soha | Record and publish the bonus video; add its link to the README; fill the three missing rows of report Appendix A from each member's own words | `README.md`, `docs/report/07-appendices.md`, `docs/contribution-log.md` |

Then each adds a row to [docs/contribution-log.md](../contribution-log.md) with the PR link.
