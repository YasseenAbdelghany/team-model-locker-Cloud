# Team Model Locker

> A versioned AWS locker for datasets, model checkpoints and reproducible ML run records.

![Course](https://img.shields.io/badge/CSE363-Cloud%20Computing-1f6feb)
![AWS](https://img.shields.io/badge/AWS-EC2%20%7C%20VPC%20%7C%20IAM%20%7C%20EBS%20%7C%20S3-ff9900)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Status](https://img.shields.io/badge/deployed-AWS%20EC2%20%C2%B7%20T1%E2%80%93T8%20passing-brightgreen)

**Team Model Locker** is the CSE363 Cloud Computing team project of six students at the Faculty of Computer Science & Engineering, Alamein International University. It is a small cloud service that keeps every version of a student ML team's datasets and checkpoints, records which data produced which model and score, and shares one exact file through a short-lived private link. It runs as a Docker Compose stack on Amazon EC2 inside a custom VPC, with PostgreSQL on a persistent EBS volume and artifacts in a private, versioned S3 bucket.

**Web dashboard:** `https://<domain>/` (sign in with a member or lead token): overview, artifacts with upload, history, exact-version download and restore, runs and the leaderboard, releases, and live system checks. A member sees their access with the lead-only actions locked; the lead also gets the release decision with a confirmed promotion and a Team page (`GET /team`, `GET /activity`, 403 for a member). The API documentation stays at `/docs`.

**Final report for submission:** [docs/Team-Model-Locker-Final-Report-v2.pdf](docs/Team-Model-Locker-Final-Report-v2.pdf): Part I the technical report (main body within the brief's 5–10 pages, the bonus as Appendix G), Part II the evidence pack with every screenshot and what it proves. The full version with the bonus as report section 6 is kept unchanged as [docs/Team-Model-Locker-Final-Report.pdf](docs/Team-Model-Locker-Final-Report.pdf).

**Before a live demo or the discussion:** follow [docs/operations/live-demo-setup.md](docs/operations/live-demo-setup.md) and run `bash scripts/demo/preflight.sh` on the instance; the [discussion run sheet](docs/operations/discussion-run-sheet.md) maps every line of the discussion rubric to a live command and a presenter.

**Milestone B (technical checkpoint):** [docs/milestones/Milestone-B-Technical-Checkpoint.docx](docs/milestones/Milestone-B-Technical-Checkpoint.docx) (Word, submitted), also as [PDF](docs/milestones/Milestone-B-Technical-Checkpoint.pdf).

---

## Contents

- [The problem](#the-problem)
- [What the MVP does](#what-the-mvp-does)
- [Architecture](#architecture)
- [Key workflows](#key-workflows)
- [Tech stack](#tech-stack)
- [Team](#team)
- [Project plan](#project-plan)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Bonus: MCP server and AI agent](#bonus-mcp-server-and-ai-agent)
- [How we work](#how-we-work)
- [Security and data policy](#security-and-data-policy)
- [Cost](#cost)
- [Documentation index](#documentation-index)
- [Academic integrity and AI assistance](#academic-integrity-and-ai-assistance)
- [References](#references)

---

## The problem

Student ML teams train on Colab or Kaggle, keep code on GitHub (which rejects files over 100 MB) and push models to Hugging Face. The score stays in a notebook, the checkpoint in one place and the dataset in another. When a member reports **F1 = 0.91**, nobody can say which `best.ckpt` and which version of the data produced it, and the next run that saves `best.ckpt` quietly replaces it.

**Intended users**

| User | What they do |
|---|---|
| Team member | Uploads datasets and checkpoints, logs training runs, downloads exact versions |
| Team lead | Everything a member does, plus promoting the winning checkpoint to the handed-in **release** |

## What the MVP does

| # | Workflow | Creates | Retrieves later |
|---|---|---|---|
| 1 | **Upload and retrieve a versioned artifact.** The API records the upload as *pending* and returns a presigned URL, so the file goes straight to S3. The API then checks the S3 version, size and checksum and marks the record *committed*. Uploading the same name again creates a new version instead of replacing the old one. | Artifact version (S3 object version + database record) | Version history, restore of an earlier version, a 15-minute download link for one exact version |
| 2 | **Log and compare training runs.** A member records a run that links one dataset version and one checkpoint version with its metrics (for example F1 and accuracy). | Run + metrics in PostgreSQL | Leaderboard such as "best F1 on dataset v3"; the lead promotes the winner to release |

**Out of scope:** the service trains and serves no models. The MVP uses **synthetic test data and small files only**.

## Architecture

**As-deployed diagram** (CORE-01, source [docs/architecture/architecture.py](docs/architecture/architecture.py); dashed = planned or not deployed):

![As-deployed architecture](docs/architecture/architecture.png)

Both workflows are traced layer by layer in [docs/architecture/workflows.md](docs/architecture/workflows.md). The Mermaid diagram below is the approved **Milestone A planned design**, kept for reference.

```mermaid
flowchart TB
    member["Team member / lead<br/>browser · curl · scripts"]
    admin["Team admin<br/>authorized /32 IPs only"]

    subgraph aws["AWS Learner Lab · us-east-1"]
        iam["IAM · LabRole<br/>via LabInstanceProfile"]
        s3[("S3 artifact bucket<br/>versioning · Block Public Access · SSE-S3")]
        snap[("EBS snapshots")]

        subgraph vpc["VPC 10.20.0.0/16"]
            igw["Internet Gateway"]
            s3ep["S3 gateway endpoint"]

            subgraph pub["Public subnet 10.20.1.0/24 · us-east-1a"]
                subgraph ec2["EC2 t3.small · Amazon Linux 2023 · IMDSv2<br/>SG: 443 + 80 from anywhere · 22 from team /32 · no 5432 / 8000"]
                    subgraph compose["Docker Compose stack · started by systemd at boot"]
                        proxy["proxy · Caddy<br/>only published ports 80 / 443"]
                        api["api · FastAPI<br/>port 8000, internal only"]
                        db[("db · PostgreSQL 16<br/>port 5432, internal network only")]
                    end
                end
                ebs[("EBS gp3 data volume<br/>mounted at /data")]
            end

            subgraph priv["Private subnet 10.20.2.0/24 · no IGW route · no NAT"]
                reserved["Reserved for internal-tier resources"]
            end
        end
    end

    member -- "HTTPS 443" --> igw
    admin -- "SSH 22" --> igw
    igw --> proxy
    proxy --> api
    api --> db
    db -. "bind mount /data/postgres" .-> ebs
    ebs -. "snapshot / restore" .-> snap
    api -- "presign · HEAD · copy<br/>role credentials, no stored keys" --> s3ep
    s3ep --> s3
    ec2 -. "assumes" .-> iam
    member -- "presigned PUT / GET, 15 min" --> s3
```

| Layer | Design | Lead |
|---|---|---|
| Compute | One Amazon Linux 2023 **EC2 t3.small** in us-east-1a, IMDSv2 required. A systemd unit starts the stack at boot, so it comes back after every Learner Lab stop. | Yasseen |
| Network | Custom VPC `10.20.0.0/16`. Public subnet `10.20.1.0/24` routes to the Internet Gateway. Private subnet `10.20.2.0/24` has **no IGW route and no NAT** and is reserved for internal-tier resources. An S3 **gateway endpoint** (free) carries S3 traffic. | Yasseen |
| Containers | `proxy` (Caddy, HTTPS) → `api` (FastAPI, our own multi-stage, non-root image with a health check) → `db` (PostgreSQL 16 on an internal Compose network). | Arsany |
| Storage | **EBS gp3** volume at `/data` holds PostgreSQL files and is snapshotted and restored. **S3** holds artifact bytes with versioning, Block Public Access and SSE-S3. | Muhammed |
| Identity | The instance uses **LabInstanceProfile (LabRole)**. No access keys are stored anywhere. An IAM matrix records allowed and denied actions. | Muhammed |
| Operations | AWS CLI scripts for status, snapshots and an S3-versus-database reconciliation check; cost table and cleanup checklist. | Mostafa |

### Network boundaries

| Port | Source | Purpose | Status |
|---|---|---|---|
| 443/tcp | `0.0.0.0/0` | HTTPS to Caddy | Allowed |
| 80/tcp | `0.0.0.0/0` | Certificate validation and redirect to HTTPS | Allowed (closed for the bonus if Caddy uses TLS-ALPN on 443) |
| 22/tcp | Team members' `/32` addresses | Administration | Allowed, restricted |
| 8000/tcp | — | FastAPI | **No rule.** Reachable only through Caddy. |
| 5432/tcp | — | PostgreSQL | **No rule and never published.** Reachable only on the internal Compose network. |

### Why two storage services

| Data | Where | Why |
|---|---|---|
| Dataset and checkpoint **bytes** | S3 | Large, written once, versioned, shared by short-lived link, durable without managing disks |
| **Records**: artifacts, versions, runs, metrics, releases, users | PostgreSQL on EBS | Small, relational, queried and joined (leaderboards), needs transactions and a persistent block device |

## Key workflows

<details>
<summary><b>Workflow 1 · Upload, verify and retrieve an exact artifact version</b></summary>

```mermaid
sequenceDiagram
    autonumber
    actor M as Member
    participant A as API (FastAPI)
    participant D as PostgreSQL
    participant S as S3 (versioned)
    M->>A: POST /artifact-versions {kind, name, size, sha256}
    A->>D: INSERT version (status = pending)
    A-->>M: presigned PUT URL (15 min)
    M->>S: PUT file bytes directly, not through the API
    S-->>M: x-amz-version-id
    M->>A: POST /artifact-versions/{id}/commit {s3_version_id}
    A->>S: HEAD that exact version → size, checksum
    alt size and checksum match
        A->>D: UPDATE status = committed
        A-->>M: 200 committed
    else missing or mismatch
        A->>D: UPDATE status = failed
        A-->>M: 409 failed, cannot be used in a run
    end
    M->>A: GET /artifact-versions/{id}/download
    A-->>M: presigned GET for that exact VersionId (15 min)
```

</details>

<details>
<summary><b>Workflow 2 · Log runs, compare scores and promote a release</b></summary>

```mermaid
sequenceDiagram
    autonumber
    actor M as Member
    actor L as Team lead
    participant A as API (FastAPI)
    participant D as PostgreSQL
    M->>A: POST /runs {dataset_version_id, checkpoint_version_id, metrics}
    A->>D: both versions exist, are committed and of the right kind?
    A->>D: INSERT run + metrics
    A-->>M: 201 {run_id}
    M->>A: GET /leaderboard?dataset_version_id=…&metric=f1
    A->>D: rank runs on that dataset version only
    A-->>M: ranked runs
    L->>A: POST /releases {run_id}
    A->>A: role must be lead (a member gets 403)
    A->>D: INSERT release with the exact checkpoint version
    A-->>L: 201 release
```

</details>

The full endpoint list, data model and configuration variables are in the [API and data contract](docs/architecture/api-contract.md).

## Tech stack

| Concern | Choice |
|---|---|
| Cloud | AWS Academy Learner Lab, `us-east-1` · EC2, VPC, IAM (LabRole), EBS, S3, AWS CLI |
| Application | Python 3.12, FastAPI, Pydantic, boto3 |
| Database | PostgreSQL 16 |
| Reverse proxy | Caddy 2 (automatic HTTPS) |
| Containers | Docker, Docker Compose v2 |
| Automation | Bash + AWS CLI v2 |
| Testing | pytest, shell smoke checks |
| Bonus (optional) | MCP server over Streamable HTTP + an in-app AI agent |

## Team

| # | Member | GitHub | ID | Lead area | Owns in this project | Requirements |
|---|---|---|---|---|---|---|
| 1 | **Ahmed Khaled Ahmed** | [@ahklsfg](https://github.com/ahklsfg) | 23101545 | Solution architect / researcher | Architecture, research, three design decisions, integration review, runs data model and API | Research · Workflow 2 |
| 2 | **Yasseen Ahmed ElSayed** | [@YasseenAbdelghany](https://github.com/YasseenAbdelghany) | 23101608 | AWS compute and networking | EC2, VPC, subnets, routes, security groups, network boundary tests | R1 · R2 · T6 (network) |
| 3 | **Muhammed Adel Abdulrahman** | [@MuhammedAdel68](https://github.com/MuhammedAdel68) | 23101899 | Identity and storage | LabRole and IAM matrix, S3 versioning, presigned URLs, EBS, snapshot recovery | R3 · R4 · R5 · T3–T6 |
| 4 | **Arsany Refaat Fathy** | [@ArsanyRefaat](https://github.com/ArsanyRefaat) | 23101553 | Docker and deployment | Dockerfile, Compose, health checks, Caddy, EC2 deployment | R6 · T1–T3 · T8 |
| 5 | **Mostafa Mohamed Ahmed** | [@mstfaBarakat](https://github.com/mstfaBarakat) | 23101601 | Automation and cost | AWS CLI scripts, monitoring, cost, cleanup | R7 · R8 · T7 · T8 |
| 6 | **Soha Hossam Eldin** | [@Sohahossam](https://github.com/Sohahossam) | 23101397 | Testing and documentation | Tests T1–T8, README, report, contribution log, final submission | T1–T8 · docs |

Every member leads one area, makes identifiable commits and must be able to answer questions beyond their own area in the final demonstration.

## Project plan

| Milestone | When | Goal | Status |
|---|---|---|---|
| **A** · Proposal and architecture | Week 11 | 1–2 page proposal, architecture, cost and risk, team roles | ✅ Submitted ([proposal](docs/proposal/milestone-a-proposal.pdf)) |
| **B** · Technical checkpoint | Week 13 | Local multi-container vertical slice, initial Dockerfile and Compose, EC2/VPC evidence, risks | ✅ Done |
| **C** · Final submission | Week 14 | Full deployment on AWS, tests T1–T8, report, README, evidence, live demo | 🟢 Deployed, T1–T8 passing, bonus MCP server and agent verified on AWS, final report done |
| Bonus · AI agent and MCP | After core | Remote MCP server, in-app agent, Claude and Codex clients (10 marks) | ⬜ Optional |

Work is tracked as [GitHub issues](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues) across three [milestones](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/milestones), grouped by milestone and labelled by requirement (`R1 · EC2` … `R8 · Ops & cost`). Each issue states its owner, dependencies, tasks, acceptance criteria and the evidence to capture. The detailed plan, ownership matrix and dependency graph are in **[docs/project-plan.md](docs/project-plan.md)**.

### Where each member starts

Everyone begins with [ONBOARD](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/1). Parent issues: [Milestone B](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/2) · [Workflow 1](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/16) · [Workflow 2](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/19) · [Bonus](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/23).

| Member | Milestone B | Milestone C core | Workflow | Bonus |
|---|---|---|---|---|
| Ahmed | [B-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/3) | [CORE-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/9) | [APP-02a](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/20) | [BONUS-01a](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/24) |
| Yasseen | [B-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4) | [CORE-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) | — | [BONUS-01d](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/27) |
| Muhammed | [B-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/5) | [CORE-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11) | [APP-00](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/15) · [APP-01a](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/17) | [BONUS-01c](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/26) |
| Arsany | [B-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/6) | [CORE-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/12) | [APP-01b](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/18) | [BONUS-01e](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/28) |
| Mostafa | [B-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/7) | [CORE-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/13) | [APP-02b](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/21) | [BONUS-01b](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/25) |
| Soha | [B-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/8) | [CORE-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/14) | [APP-02c](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/22) | [BONUS-01f](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/29) |

### Requirement traceability

| Requirement | Lead | Supporting | Work items | Verified by |
|---|---|---|---|---|
| R1 · EC2 compute and delivery | Yasseen | Arsany | [B-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4), [CORE-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) | T1, T6 |
| R2 · VPC and network isolation | Yasseen | Muhammed | [B-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4), [CORE-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) | T6 |
| R3 · IAM and access control | Muhammed | Yasseen | [B-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/5), [CORE-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11), [APP-00](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/15) | T6 |
| R4 · EBS persistence and recovery | Muhammed | Arsany | [CORE-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11) | T3, T5 |
| R5 · S3 versioning and protected sharing | Muhammed | Arsany | [B-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/5), [CORE-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11), [APP-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/16) | T4 |
| R6 · Docker multi-container solution | Arsany | Ahmed | [B-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/6), [CORE-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/12) | T2, T3, T8 |
| R7 · AWS CLI and repeatable operations | Mostafa | Muhammed | [B-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/7), [CORE-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/13) | T7 |
| R8 · Operations, reliability and cost | Mostafa | Arsany, Soha | [B-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/7), [CORE-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/13) | T8 |
| Research · three design decisions | Ahmed | Everyone | [CORE-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/9) | Report §4 |
| Testing and documentation | Soha | Everyone | [B-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/8), [CORE-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/14), [APP-02c](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/22) | T1–T8 |

## Repository structure

```text
team-model-locker-Cloud/
├── app/                  FastAPI service, Dockerfile, .dockerignore      Ahmed · Arsany · Muhammed · Mostafa
├── db/init/              PostgreSQL schema and synthetic seed (SQL)      Ahmed
├── proxy/                Caddyfile (reverse proxy, HTTPS)                Arsany
├── infra/
│   ├── network/          VPC, subnets, routes, SG, S3 endpoint (CLI)     Yasseen
│   ├── ec2/              user-data bootstrap, systemd unit               Yasseen · Arsany
│   └── storage/          S3 bucket setup, EBS mount, lifecycle           Muhammed
├── scripts/              Reusable AWS CLI operations scripts             Mostafa
├── tests/                Smoke and API tests (local and EC2)             Soha
├── mcp/  agent/          Bonus: MCP server and in-app agent              Bonus team
├── docs/
│   ├── architecture/     Diagram, workflows, API and data contract       Ahmed
│   ├── decisions/        Three design-decision records (ADRs)            Ahmed
│   ├── infrastructure/   Network, EC2, IAM matrix, storage docs          Yasseen · Muhammed
│   ├── operations/       Runbook, cost estimate, cleanup, risk register  Mostafa
│   ├── testing/          Test matrix T1–T8                               Soha
│   ├── evidence/         Sanitized outputs and screenshots per test      Everyone
│   ├── report/           Technical report sources                        Soha
│   ├── proposal/         Milestone A proposal                            —
│   ├── project-plan.md   Plan, ownership, dependencies, conventions
│   └── contribution-log.md
├── compose.yaml          Compose stack (proxy, api, db)                  Arsany   · added in B-04
├── .env.example          Configuration placeholders, no secrets          Arsany   · added in B-04
├── CONTRIBUTING.md       Branching, commits, reviews, Definition of Done
└── README.md
```

## Getting started

Every command below was run on 2026-12-17: locally for development, and on AWS for the deployment the tests in [docs/testing/test-matrix.md](docs/testing/test-matrix.md) refer to.

### Prerequisites

| Tool | Version | Used for |
|---|---|---|
| Git | 2.40+ | Source control |
| Docker Desktop or Docker Engine | Compose v2 | Local stack |
| Python | 3.12 | Running the tests |
| AWS Academy Learner Lab | region `us-east-1` | Deployment (scripts run in CloudShell, no local AWS setup needed) |

Windows users: run shell scripts from Git Bash, WSL, CloudShell or the EC2 host. The repository forces LF line endings through `.gitattributes`.

### Local startup

```bash
git clone https://github.com/YasseenAbdelghany/team-model-locker-Cloud.git
cd team-model-locker-Cloud
cp .env.example .env              # replace every change-me; leave S3_BUCKET empty to run without S3
docker compose up -d --build
docker compose ps                 # proxy, api and db: "healthy"
curl -k https://localhost/health  # Caddy serves localhost with its own local certificate
```

Only the proxy publishes ports (80, 443); the API and the database are reachable only inside Docker. Data stays in the `pgdata` volume across `docker compose down` / `up -d`; `docker compose down -v` deletes it (local only, never on EC2). Init scripts in `db/init/` run only on an empty data directory; apply a new numbered script to an existing database with `docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < db/init/<file>.sql`.

Every endpoint except `/health` needs `Authorization: Bearer <token>`. At start-up the API creates `lead-demo` (`SEED_LEAD_TOKEN`) and `member-demo` (`SEED_MEMBER_TOKEN`) from `.env`, storing only SHA-256 hashes. The interactive API documentation is at `/docs`.

### AWS deployment

About 15 minutes from an empty Learner Lab account. Details and the reasons for each setting are in [docs/infrastructure](docs/infrastructure/README.md).

**In CloudShell** (AWS console → CloudShell, region us-east-1):

```bash
git clone https://github.com/YasseenAbdelghany/team-model-locker-Cloud.git && cd team-model-locker-Cloud
bash infra/network/create-network.sh        # VPC, public + private subnets, IGW, routes, S3 endpoint, security group
bash infra/network/allow-ssh.sh <ip> <name>  # optional: SSH from one /32 per team member
bash infra/ec2/launch-instance.sh            # t3.small, Amazon Linux 2023, IMDSv2, LabInstanceProfile, Docker bootstrap
bash infra/storage/s3-setup.sh               # private, versioned, encrypted bucket with lifecycle rules
bash infra/storage/ebs-create-attach.sh      # 10 GiB gp3 data volume in the instance's AZ
```

**On the instance** (EC2 → tml-app → Connect → Session Manager, then `sudo su - ec2-user`):

```bash
git clone https://github.com/YasseenAbdelghany/team-model-locker-Cloud.git /opt/team-model-locker
cd /opt/team-model-locker
sudo bash infra/storage/ebs-mount.sh         # XFS on the data volume, mounted at /data by UUID
bash infra/ec2/deploy.sh                     # .env with random secrets, build, start, health wait, systemd at boot
```

`deploy.sh` prints the address: `https://<public-ip-with-dashes>.sslip.io`. Caddy obtains a Let's Encrypt certificate for it automatically. After every lab restart the instance gets a new IP and `model-locker.service` points Caddy at the new name before starting the stack.

On a fresh deployment, run `sudo systemctl start model-locker` once after `deploy.sh`. `deploy.sh` only enables the unit, and systemd runs its `ExecStop` (`docker compose down`) only for a unit that was started. Otherwise Docker restarts the old containers itself at the next boot, possibly before `/data` is mounted, and PostgreSQL starts on an empty directory while `/health` still answers 200 ([rehearsal on a simulated host](docs/evidence/T3/2026-12-17_reboot-scenarios-fake-host_arsany.txt)). If data is missing after a reboot: check `findmnt /data`, then `docker compose up -d --force-recreate db api`.

### Testing

```bash
cd app && TEST_ADMIN_URL=postgresql://postgres@localhost:5432/postgres pytest   # 55 API tests (PostgreSQL + moto S3)
```

End to end against a deployment (both workflows, 29 checks; on the instance the tokens come from `.env`):

```bash
cd /opt/team-model-locker && set -a && . ./.env && set +a
BASE_URL=https://$SITE_ADDRESS MEMBER_TOKEN=$SEED_MEMBER_TOKEN LEAD_TOKEN=$SEED_LEAD_TOKEN bash tests/smoke/workflows.sh
```

Container checks on the Docker host: `bash tests/smoke/stack.sh` (T2; `--recreate` adds T3, `--drill` the T8 drill with a measured recovery time). Operations checks: `bash scripts/status.sh` (AWS resources) and `bash scripts/reconcile-s3-db.sh` (S3 vs database, report only). Backup and restore: `bash infra/storage/snapshot-restore-test.sh`. Results of T1–T8 with evidence: [docs/testing/test-matrix.md](docs/testing/test-matrix.md).

### Troubleshooting

The [operations runbook](docs/operations/runbook.md) lists the session routine, health checks, failure scenarios with fixes, and every incident met during the project.

### Teardown

Follow the [cleanup checklist](docs/operations/cleanup-checklist.md) in order (instance, volumes, snapshots, bucket versions, endpoint, security group, IGW, subnets, VPC) and finish with the tag query that must return nothing.

## Bonus: MCP server and AI agent

> Optional bonus (BONUS-01, #23–#29). It runs only when `compose.bonus.yaml` is added, so the core stack is
> unchanged without it. Owners: agent Ahmed (#24), tools Mostafa (#25), auth Muhammed (#26), DNS/HTTPS Yasseen
> (#27), container/proxy Arsany (#28), docs/demo Soha (#29).

![MCP server and agent](docs/architecture/architecture-bonus.png)

A separate `mcp` container exposes five typed tools over **Streamable HTTP** at `https://<domain>/mcp`, behind the
same Caddy on 443. Every tool calls the application API with the **caller's own token**; the MCP server has no
database credentials and no route to the database. Auth happens in three places: ① the MCP middleware answers `401`
unless the bearer token is valid (`GET /me`), ② the API enforces roles (`403` when a member promotes), ③ the agent asks
before any write tool. Details: [mcp/README.md](mcp/README.md), [agent/README.md](agent/README.md).

| Tool | Kind | What it does |
|---|---|---|
| `whoami` | read | username and role of this token |
| `list_dataset_versions(dataset_name)` | read | every version of a dataset, plus the latest committed one |
| `rank_runs(dataset_version_id, metric="f1", limit=5)` | read | runs on exactly one dataset version, best first |
| `get_run(run_id)` | read | one run with its metrics and exact versions |
| `promote_release(run_id, note)` | **write**, lead only | makes the run's checkpoint version the release |

**Prerequisites.** The core deployment works (`https://<domain>/health` → 200); Docker Compose v2; Python 3.12 for
the agent and the checks; for Claude, a claude.ai account; for Codex, a Codex sign-in (or a TA-approved alternative).

**Environment variables** (`.env`, never committed; placeholders in `.env.example`):

| Variable | Where | Meaning |
|---|---|---|
| `COMPOSE_FILE=compose.yaml:compose.bonus.yaml` | server `.env` | every `docker compose` command and the systemd unit include `mcp` |
| `MCP_METRICS`, `MCP_AUTH_CACHE_SECONDS`, `MCP_ALLOWED_HOSTS` | server `.env` | metric allow-list, token cache (30 s), optional Host allow-list |
| `DUCKDNS_DOMAIN`, `DUCKDNS_TOKEN` | server `.env` | optional stable name ([runbook](docs/operations/runbook.md#mcp-endpoint-reachability-bonus-bonus-01d-27)) |
| `SEED_LEAD_TOKEN`, `SEED_MEMBER_TOKEN` | server `.env` | the lead and the read-only member tokens |
| `TML_TOKEN`, `MCP_URL` | your shell | the agent's token and endpoint |
| `LLM_API_KEY` (or `ant auth login`), `LLM_PROVIDER`, `LLM_MODEL` | your shell / local `.env` | the agent's model; the key never goes in Git, chat or the video |
| `TML_MCP_TOKEN` | your shell | Codex's token |

**Run locally.**
```bash
cp .env.example .env                     # SITE_ADDRESS=localhost, long random SEED_* tokens
docker compose -f compose.yaml -f compose.bonus.yaml up -d --build
curl -sk -o /dev/null -w '%{http_code}\n' -X POST https://localhost/mcp     # 401
python -m pytest -q mcp/tests agent/tests                                    # no key, no AWS needed
```

**Deploy on EC2** (after the core deployment above), on the instance in `/opt/team-model-locker`:
```bash
git pull --ff-only
echo 'COMPOSE_FILE=compose.yaml:compose.bonus.yaml' >> .env
sed -i '/^MCP_ALLOWED_HOSTS=/d' .env; echo 'MCP_ALLOWED_HOSTS=pending' >> .env   # refresh-site-address.sh sets the name
bash infra/ec2/deploy.sh                                            # builds and starts mcp as well
```
From a laptop: `bash infra/network/verify-mcp-endpoint.sh <domain>` → `RESULT: MCP endpoint reachable and locked down`.

**MCP URL:** `https://<SITE_ADDRESS>/mcp`, e.g. `https://54-161-56-181.sslip.io/mcp`. The sslip.io name follows the
public IP, so it changes after a lab restart unless a DuckDNS name is used.

**Tokens.** Create with `python -c "import secrets; print(secrets.token_urlsafe(32))"`, put it only in the server
`.env`, restart `api`. Use the member token for Claude/Codex (read-only), the lead token for the promotion.
Rotation and leaks: [mcp/README.md → Tokens](mcp/README.md#tokens).

**Claude:** Customize → Connectors → Add custom connector → URL `https://<domain>/mcp` → sign-in **API key** sent in
the `authorization` header with the value `Bearer <token>`. **Codex** (`~/.codex/config.toml`, token in the
environment only):
```toml
[mcp_servers.team_model_locker]
url = "https://<domain>/mcp"
bearer_token_env_var = "TML_MCP_TOKEN"
```
Full steps: [mcp/README.md → Connect a client](mcp/README.md#connect-a-client).

**Agent:** `TML_TOKEN=<lead token> python -m agent "Find the latest version of dataset sentiment-reviews, rank its
runs by F1 and promote the winner"`.

**Troubleshooting.**

| Symptom | Fix |
|---|---|
| Wrong URL or port: connection refused / 404 | the URL is `https://<domain>/mcp` on 443, no port; a 404 means the stack runs without `compose.bonus.yaml` |
| Certificate not issued | wait ~30 s after start; check `docker compose logs proxy`, that 80/443 are open and DNS points at the current IP |
| `401` | header missing or not `Authorization: Bearer <token>`, or the token was rotated |
| `403` on `promote_release` | expected for a member token; use the lead token |
| New IP after a lab restart | the sslip.io name changed: update the Claude connector and Codex `url`, or use DuckDNS |
| `421 Invalid Host header` | `MCP_ALLOWED_HOSTS` does not match the current name |

Demo video plan: [docs/bonus/demo-checklist.md](docs/bonus/demo-checklist.md).

**Bonus submission document:** [docs/bonus/Bonus-AI-Agent-MCP-Submission.docx](docs/bonus/Bonus-AI-Agent-MCP-Submission.docx) (Word, 11 pages): grading map, self-check, architecture, tools, security, agent, deployment, Claude and Codex, video, reproduction.

## How we work

- **Start with your sprint report** in [docs/team](docs/team/README.md): what you own, who you depend on, and the steps for both days.
- **Every task is an issue** with one owner, acceptance criteria and the evidence to capture. Pick up your own issues first.
- **Branch per issue** (`feat/12-runs-endpoints`), open a pull request that says `Closes #12`, and ask a reviewer from **another lead area**.
- **Commit your own work** with your own Git identity. The history is part of the individual assessment.
- **Done means evidenced**: code merged, docs updated, sanitized evidence under `docs/evidence/`, test matrix row filled, contribution log updated.

Full rules: **[CONTRIBUTING.md](CONTRIBUTING.md)**.

## Security and data policy

- No credentials, `.env` files, private keys, Learner Lab session credentials, live presigned URLs or tokens in Git, ever. `.env.example` holds placeholders only.
- The EC2 instance uses the LabRole instance profile. Nobody creates or stores access keys.
- PostgreSQL and the API port are never exposed to the internet.
- **Synthetic data only.** No personal or real datasets.
- If a secret leaks, tell the team at once, rotate it and remove it from history.

## Cost

Milestone A estimate, using us-east-1 prices checked on 5 December 2026, about 80 instance-hours per month and a $50 lab budget:

| Item | Assumption | $/month |
|---|---|---|
| EC2 t3.small | $0.0208/h × 80 h | 1.66 |
| Public IPv4 | $0.005/h × 80 h | 0.40 |
| EBS gp3 | (16 + 10) GiB × $0.08 | 2.08 |
| EBS snapshots | ~1 GiB × $0.05 | 0.05 |
| S3 Standard | 1 GB + 5k PUT/LIST + 15k GET | 0.05 |
| NAT, Elastic IP, load balancer | Not used; the S3 gateway endpoint is free | 0.00 |
| **Total** | | **≈ 4.24** |

The estimate is updated with measured runtime in [docs/operations/cost-estimate.md](docs/operations/cost-estimate.md).

## Documentation index

| Document | Owner |
|---|---|
| [Project plan](docs/project-plan.md) · [**Team sprint reports**](docs/team/README.md) | Team |
| [Architecture](docs/architecture/README.md) · [API and data contract](docs/architecture/api-contract.md) | Ahmed |
| [Design decisions](docs/decisions/README.md) | Ahmed |
| [Infrastructure: network, EC2, IAM, storage](docs/infrastructure/README.md) | Yasseen · Muhammed |
| [Operations: runbook, cost, cleanup, risks](docs/operations/README.md) | Mostafa |
| [Test matrix](docs/testing/test-matrix.md) · [Evidence](docs/evidence/README.md) | Soha |
| [Technical report](docs/report/README.md) | Soha |
| [Contribution log](docs/contribution-log.md) | Everyone |

## Academic integrity and AI assistance

This repository is coursework for CSE363. Code, infrastructure, research and documentation are the team's own accountable work. External code, tutorials and references are credited where used. Any generative-AI assistance is declared and verified in the technical report's AI-assistance declaration; the initial repository scaffolding, project plan and issue backlog were prepared with AI assistance and reviewed by the team.

## References

- [IAM roles for Amazon EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html)
- [Restore an EBS volume from a snapshot](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-restoring-volume.html)
- [S3 presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)
- [S3 Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)
- [Docker Compose quickstart](https://docs.docker.com/compose/gettingstarted/)
- [Docker image-building best practices](https://docs.docker.com/build/building/best-practices/)
