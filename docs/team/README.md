# Team sprint plan · finish the core in two days

One report per engineer. Open yours, do it top to bottom, and tick the boxes in your GitHub issues as you go.

| # | Engineer | Role | Report | Main issues |
|---|---|---|---|---|
| 1 | Ahmed Khaled Ahmed | Solution architect · app data and runs API | [01-ahmed.md](01-ahmed.md) | [#3](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/3) · [#9](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/9) · [#20](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/20) |
| 2 | Yasseen Ahmed ElSayed | AWS compute and networking | [02-yasseen.md](02-yasseen.md) | [#4](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4) · [#10](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) |
| 3 | Muhammed Adel Abdulrahman | Identity and storage | [03-muhammed.md](03-muhammed.md) | [#5](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/5) · [#11](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11) · [#15](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/15) · [#17](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/17) |
| 4 | Arsany Refaat Fathy | Docker and deployment | [04-arsany.md](04-arsany.md) | [#6](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/6) · [#12](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/12) · [#18](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/18) |
| 5 | Mostafa Mohamed Ahmed | Automation and cost | [05-mostafa.md](05-mostafa.md) | [#7](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/7) · [#13](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/13) · [#21](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/21) |
| 6 | Soha Hossam Eldin | Testing and documentation | [06-soha.md](06-soha.md) | [#8](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/8) · [#14](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/14) · [#22](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/22) |

## The plan in one picture

```mermaid
flowchart LR
    K["Kickoff · 30 min<br/>everyone"] --> D1["Day 1 · build<br/>app · Docker · AWS base"]
    D1 --> CP["Day 1 end<br/>local demo works<br/>(Milestone B)"]
    CP --> AWS["Day 2 · AWS session<br/>deploy · run T1–T8"]
    AWS --> DOC["Day 2 · write-up<br/>report · README · rehearse · submit"]
```

**Realistic target:** the full core (20 marks) by the end of day 2. Today is about getting the local stack working end to end and the AWS foundation built. The bonus is optional, needs instructor approval, and only starts if the core is completely done.

## Schedule

| When | Ahmed | Yasseen | Muhammed | Arsany | Mostafa | Soha |
|---|---|---|---|---|---|---|
| **Day 1 · Kickoff (30 min)** | Confirm the API contract | Confirm deployment account, collect SSH keys | Agree version IDs with Ahmed | Agree layout and env vars with Ahmed | Accept the repo invite | Take notes, open the test matrix |
| **Day 1 · Block A (≈4 h)** | App skeleton, schema, seed, `/health`, `POST/GET /runs` | VPC, subnets, routes, SG, EC2, Docker bootstrap | S3 bucket, LabRole tests, EBS at `/data` | Dockerfile, `compose.yaml`, `.env.example`, baseline measurement | `status.sh`, risk register | Smoke test, README local steps |
| **Day 1 · Block B (≈4 h)** | Runs validation, start ADRs | systemd unit, DNS name, network docs | `auth.py`, `storage.py` | Multi-stage non-root image, Caddy, networks; then artifact API | Leaderboard + releases API | Fresh-clone check, workflow tests |
| **Day 1 · End** | ✅ Local demo: create a run and read it back, from a fresh clone (Milestone B) | | | | | |
| **Day 2 · AWS session (4 h, all online)** | Trace review, diagram | Network tests T6 | T3, T4, T5, IAM part of T6 | Deploy on EC2, T1, T2, T8 | T7, failure drill T8, cleanup test | Record every test live |
| **Day 2 · Write-up** | Report §1, §2, §4 + 3 ADRs | Report §3 (EC2/VPC) | Report §3 (IAM/EBS/S3) | Report §3 (Docker) | Report §6, cost | Assemble report, README, rehearse, submit |

## Critical handoffs

If one of these is late, someone else is blocked. Post in the team chat the moment you deliver.

| # | From → To | What | Needed by |
|---|---|---|---|
| 1 | Everyone → Yasseen | SSH **public** key + current IP | Kickoff |
| 2 | Ahmed → Arsany, Mostafa, Muhammed, Soha | App skeleton, schema, start command (merged to `main`) | Middle of Block A |
| 3 | Arsany → everyone | `compose.yaml` + `.env.example` so everyone runs the stack locally | End of Block A |
| 4 | Yasseen → Muhammed, Arsany, Mostafa | EC2 public IP, SSH access, instance ID | End of Block A |
| 5 | Muhammed → Arsany, Mostafa | Bucket name, `/data/postgres` mounted on EC2 | End of Block A |
| 6 | Muhammed → Arsany, Mostafa | `auth.py` (`get_current_user`, `require_role`) and `storage.py` | Middle of Block B |
| 7 | Arsany → Ahmed | Before/after image size and build time | End of Day 1 |
| 8 | Everyone → Soha | Evidence files and report sections | Day 2 write-up |

## How we use AWS without sharing passwords

- All final resources live in **Yasseen's Learner Lab account**. Nobody shares Learner Lab logins or the `vockey` key.
- Each member SSHes into the EC2 instance with **their own key** (send Yasseen your public key).
- On the instance, the AWS CLI works through the **LabRole instance profile**, so Muhammed and Mostafa run their S3, EBS and status commands from the instance itself. If LabRole denies an action, Yasseen runs it in his console session while you watch.
- The instance only runs while Yasseen's lab session is open. **The Day 2 AWS session is the team's shared window**: everyone online, everyone runs their tests.
- Before Day 2, rehearse your AWS part in your **own** Learner Lab so nothing is tried for the first time in the shared session.

### Learner Lab rules that matter to us

| Rule (from the Learner Lab README) | What we do |
|---|---|
| A session lasts 4 hours, but pressing **Start Lab** again before the timer reaches 0:00 refreshes it | Yasseen refreshes the timer during the Day 2 session, so the 4-hour limit doesn't cut off the shared work |
| When a session ends, running instances are stopped; the **next Start Lab starts them again** with a new public IP | The systemd unit brings the stack back; log the new IP and update DNS every session |
| The budget shown in the lab updates only every 8–12 hours; **going over it disables the account and deletes everything** | Stop the instance when not working; Mostafa logs the credit every session |
| **Reset** permanently deletes everything in the account | Nobody presses Reset |
| Route 53 cannot register domains | Use `<ip-with-dashes>.sslip.io` as the HTTPS name |
| LabRole has permissions close to the console user's | AWS CLI on the instance can do the S3, EBS and snapshot work |
| CloudShell has the lab credentials. The lab's own terminal has `labsuser.pem`, but its AWS CLI answers as `assumed-role/runserver` (the lab platform's server), **not our account** | Run every AWS script in **CloudShell** and check first that `aws sts get-caller-identity` shows `assumed-role/voclabs/…`; use the lab terminal only for SSH |
| CloudWatch is on the allowed list | Mostafa captures real EC2 metrics |
| Instance types nano to large, max 9 running; EBS up to 100 GB, gp2/gp3 | Our t3.small + 16 GiB + 10 GiB gp3 design fits |
| VPN connections keep charging after the session | We do not create any |

Never commit the lab's README links: they contain a session key in the URL.

## Shared values (use exactly these)

| Thing | Value |
|---|---|
| Region / AZ | `us-east-1` / `us-east-1a` |
| Repo on EC2 | `/opt/team-model-locker` |
| PostgreSQL user / database | `locker` / `locker` |
| PostgreSQL data on EC2 | `/data/postgres` (EBS) |
| Ports | Caddy `80/443` (only published ports) · API `8000` internal · DB `5432` internal |
| S3 bucket | `tml-artifacts-<account-id>` |
| S3 key layout | `artifacts/<kind>/<artifact_id>/<filename>` |
| Seed dataset version | `11111111-1111-1111-1111-111111111111` |
| Seed checkpoint version | `22222222-2222-2222-2222-222222222222` |
| Tags on every AWS resource | `Project=team-model-locker`, `Owner=<first-name>` |
| Env variable names | See *Configuration* in [api-contract.md](../architecture/api-contract.md) |

## Rules that save marks

1. **Commit your own work from your own GitHub account.** The history is graded individually.
2. One branch per issue, a PR with `Closes #N`, one reviewer from another area, squash-merge.
3. Never commit `.env`, keys, tokens, Learner Lab credentials or live presigned URLs.
4. Every test result goes in `docs/evidence/T<n>/` as text output (`| tee file.txt`), and Soha records it in the test matrix.
5. Add a row to `docs/contribution-log.md` with every PR.
6. Stuck for more than 30 minutes? Post in the team chat with the error. Do not wait.
