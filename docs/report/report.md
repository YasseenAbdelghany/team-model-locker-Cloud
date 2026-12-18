<!-- Assembled from docs/report/0*.md by build-pdf.py. Edit the section files, then rebuild. -->

# Team Model Locker

**A versioned AWS locker for datasets, model checkpoints and reproducible ML run records**

CSE363 Cloud Computing · Technical report, Milestone C

Faculty of Computer Science & Engineering, Alamein International University

| # | Member | ID | Lead area |
|---|---|---|---|
| 1 | Ahmed Khaled Ahmed | 23101545 | Solution architect / researcher |
| 2 | Yasseen Ahmed ElSayed | 23101608 | AWS compute and networking |
| 3 | Muhammed Adel Abdulrahman | 23101899 | Identity and storage |
| 4 | Arsany Refaat Fathy | 23101553 | Docker and deployment |
| 5 | Mostafa Mohamed Ahmed | 23101601 | Automation and cost |
| 6 | Soha Hossam Eldin | 23101397 | Testing and documentation |

**Repository:** https://github.com/YasseenAbdelghany/team-model-locker-Cloud

**Core deployment tested on:** 17–18 December 2026 (T1–T8) · **Bonus (MCP server and agent) tested on:** 18 December 2026

**Addresses used:** `https://54-161-56-181.sslip.io`, `https://100-30-214-72.sslip.io`, `https://3-81-111-13.sslip.io`, `https://3-90-241-75.sslip.io` (the Learner Lab assigns a new public IP each session)

**This document:** Part I is the technical report; Part II is the evidence pack, every screenshot and command output with what it proves.

---

# 1 · Introduction

## Problem

Student ML teams train on Colab or Kaggle, keep code on GitHub (which rejects files over 100 MB) and publish models elsewhere. The score lives in a notebook, the checkpoint in one place and the dataset in another. When a member reports F1 = 0.91, nobody can say which `best.ckpt` and which version of the data produced it, and the next run that saves `best.ckpt` silently replaces it.

## Users

| User | Needs |
|---|---|
| Team member | Upload datasets and checkpoints, record training runs with metrics, download one exact version |
| Team lead | Everything a member does, plus promoting the winning checkpoint to the release the team hands in |

## Scope

Team Model Locker is a small cloud service on AWS that keeps every version of a team's datasets and checkpoints, records which data produced which model and score, and shares one exact file through a short-lived private link. It does not train or serve models, and it uses **synthetic data and small files only**.

## Functional requirements

| ID | Requirement | Implemented by |
|---|---|---|
| F1 | Upload an artifact; uploading the same name again creates a new version, never an overwrite | Workflow 1 (APP-01) |
| F2 | Verify each upload (S3 version, size, SHA-256) before it can be used; failed uploads stay visible but unusable | Workflow 1 |
| F3 | List versions, download one exact version through a 15-minute link, restore an older version as the newest | Workflow 1 |
| F4 | Record a run on one committed dataset version and one committed checkpoint version, with validated metrics | Workflow 2 (B-01, APP-02a) |
| F5 | Rank runs on one dataset version by a metric; only a lead can promote a release | Workflow 2 (APP-02b) |
| F6 | Trace any score to the exact S3 versions of its data and model | `db/queries/trace.sql` |
| F7 | Every call except `/health` needs a personal bearer token; roles `member` and `lead` | APP-00 |

Non-functional: the stack comes back on its own after an EC2 stop/start, the database survives container recreation on a separate EBS volume, and nothing (database, API port, bucket) is reachable from the internet except through HTTPS on Caddy and presigned URLs.

---

# 2 · Architecture

![As-deployed architecture](../architecture/architecture.png)

*Figure 1. Source: `docs/architecture/architecture.py`. Dashed outlines are resources that are planned or not deployed (the private subnet holds no instance); dashed arrows are flows that exist only while used (presigned transfers, snapshots).*

## AWS services and why each is there

| Service | Role in the system |
|---|---|
| **EC2** (t3.small, Amazon Linux 2023, IMDSv2 required) | Runs the Docker Compose stack; a systemd unit starts it at boot so it returns after every Learner Lab stop |
| **VPC** `10.20.0.0/16` with a public and a private subnet | Network boundary; the public route table sends `0.0.0.0/0` to the Internet Gateway, the private one is local-only |
| **Security group** `tml-web-sg` | 443 and 80 from anywhere, 22 from team `/32` addresses only, no rule for 8000 or 5432 |
| **S3 gateway endpoint** | Keeps the API's S3 calls inside AWS at no cost |
| **IAM** LabRole through LabInstanceProfile | The API's only AWS identity; temporary credentials from the instance metadata service, no access keys anywhere |
| **EBS** gp3 volume at `/data` | Holds the PostgreSQL files; separate from the root volume so it survives instance replacement and can be snapshotted |
| **S3** private bucket | Artifact bytes with versioning, SSE-S3 and Block Public Access |

## Data flow

1. A client calls `https://<domain>/…` with its bearer token. The request crosses the IGW and the security group (443), Caddy terminates TLS and forwards to `api:8000` on the internal Compose network.
2. The API checks the token hash in PostgreSQL and reads or writes records. PostgreSQL's files are bind-mounted from `/data/postgres` on the EBS volume.
3. For file bytes the API only signs: it presigns a PUT or a GET for one exact `VersionId` with LabRole credentials, and the client transfers directly with S3. The API verifies uploads with a `HEAD` through the gateway endpoint.
4. A run joins one dataset version and one checkpoint version, so `db/queries/trace.sql` can turn any leaderboard score into the two exact S3 object versions behind it.

Full step-by-step traces through identity, network, containers and storage are in `docs/architecture/workflows.md`.

## Network and security rationale

- **Two independent controls keep the database private**: no security-group rule for 5432, and the port is never published by Compose. The same holds for the API's port 8000. (T6)
- **No stored credentials**: the instance role replaces access keys; users never receive AWS credentials, only 15-minute presigned URLs for one object version. (R3, T6)
- **Least exposure for administration**: SSH only from each member's `/32`, each with their own key.
- **Private subnet without NAT**: reserved and empty. Without a NAT Gateway an instance there could not install packages or pull images, and a NAT Gateway would cost most of the lab budget (ADR-002).

---

# 3 · Implementation

Everything below was built from scripts in the repository and runs in the AWS Academy Learner Lab, region `us-east-1`. Commands ran in CloudShell (AWS side) and through Session Manager on the instance (host side); no access keys exist anywhere.

## 3.1 EC2 and VPC (R1, R2)

[`create-network.sh`](../../infra/network/create-network.sh) builds `tml-vpc` (`10.20.0.0/16`) with a public subnet `10.20.1.0/24` and a private subnet `10.20.2.0/24`, both in `us-east-1a`. Only the public route table has `0.0.0.0/0 → tml-igw`; the private one holds the local route and the S3 prefix-list route only, so nothing in it can reach or be reached from the internet, and no NAT Gateway is paid for. A free S3 **gateway endpoint** serves both route tables.

The security group `tml-web-sg` allows 443 and 80 from anywhere (HTTPS, certificate validation and redirect) and 22 from one `/32` per team member. There is no rule for 5432 or 8000.

[`launch-instance.sh`](../../infra/ec2/launch-instance.sh) starts `tml-app`: Amazon Linux 2023, **t3.small** (2 GiB, enough for Caddy, the API, PostgreSQL and image builds; a t3.micro's 1 GiB is not), **IMDSv2 required**, `LabInstanceProfile`, 16 GiB gp3 root. [`user-data.sh`](../../infra/ec2/user-data.sh) installs Docker, Git and checksum-verified, pinned Compose (v5.8.1) and buildx (v0.39.1) plugins. A host check confirmed that a token-less metadata request is rejected (`HTTP 401`) and that the instance acts as `assumed-role/LabRole/…` with no credentials on disk.

The Learner Lab gives the instance a new public IP every session and Route 53 cannot register domains. [`refresh-site-address.sh`](../../infra/ec2/refresh-site-address.sh), run by `model-locker.service` before every start, reads the IP from IMDSv2 and sets `SITE_ADDRESS=<ip-with-dashes>.sslip.io`, a free name that resolves to that IP, so Caddy obtains a Let's Encrypt certificate automatically. Details: [network.md](../infrastructure/network.md), [ec2.md](../infrastructure/ec2.md).

## 3.2 IAM, EBS and S3 (R3, R4, R5)

**IAM.** Lab accounts cannot create users, roles or policies, so the workload uses LabRole through the instance profile. The [IAM matrix](../infrastructure/iam-matrix.md) lists every action the team, the workload and anonymous clients need, each tested: S3 object and version operations, EC2 describe and snapshot actions are allowed; `iam:CreateUser` returns `AccessDenied`; an unsigned S3 request returns 403. Inside the application, every endpoint except `/health` requires a bearer token mapped to a `member` or `lead` user (only its SHA-256 is stored), and only a lead can promote a release.

**S3.** [`s3-setup.sh`](../../infra/storage/s3-setup.sh) creates `tml-artifacts-607799084840` with versioning, all four Block Public Access settings, SSE-S3 encryption, tags and a lifecycle rule (noncurrent versions expire after 30 days, incomplete multipart uploads abort after a day). The API never streams file bytes: it returns a presigned PUT for the artifact's key, the client uploads directly, and on commit the API re-reads that exact `VersionId`, checks size and SHA-256, and only then marks the version `committed`. Downloads are presigned GETs pinned to one `VersionId` for 15 minutes; a restore copies an old version on top of the key, so history is never lost.

**EBS.** [`ebs-create-attach.sh`](../../infra/storage/ebs-create-attach.sh) creates `tml-data` (10 GiB gp3) in the instance's AZ; [`ebs-mount.sh`](../../infra/storage/ebs-mount.sh) formats it with XFS only if it is empty and mounts it at `/data` by UUID with `nofail`. PostgreSQL's files are bind-mounted from `/data/postgres` (a subdirectory, because the mount root contains `lost+found`). The container's own layer holds nothing important, a named volume would die with the root volume, and the EBS volume can be snapshotted, restored and attached elsewhere. Details: [storage.md](../infrastructure/storage.md).

## 3.3 Docker (R6)

The stack is three services in [`compose.yaml`](../../compose.yaml):

| Service | Image | Networks | Ports |
|---|---|---|---|
| `proxy` | `caddy:2.11.9-alpine` | frontend | **80, 443** (the only published ports) |
| `api` | our image from [`app/Dockerfile`](../../app/Dockerfile) | frontend, backend | none |
| `db` | `postgres:16.16-alpine` | backend (`internal: true`, no route out) | none |

Start order is health-gated (`db` healthy → `api` healthy → `proxy`), every service has a health check and `restart: unless-stopped`, `DATABASE_URL` is assembled from the `POSTGRES_*` values so the two cannot drift, and the API receives only the variables it needs. The two image improvements are a **multi-stage build** (dependencies installed into a venv in a builder stage; pip, setuptools, wheel and byte-code caches are left out of the runtime virtualenv; only the base image's own pip remains) and **non-root execution** (uid 10001 with a root-owned, read-only code tree), plus a built-in health check and pinned base images. Measured on the EC2 host, the image went from 204 MB to **194 MB** and from root to uid 10001, for 2.7 s more on a cold build ([measurement](../decisions/measurements/docker-build.md)).

[`deploy.sh`](../../infra/ec2/deploy.sh) deploys from a clean checkout: it pulls `main`, creates `.env` once with random secrets (chmod 600, never committed), refuses to start if `/data` is not mounted, starts the stack, waits for health and enables the systemd unit that brings the stack back after every lab restart.

## 3.4 AWS CLI (R7)

Every AWS resource was created by a commented script with inputs, expected output and exit codes, which doubles as documentation and lets the environment be rebuilt after a lab reset. [`status.sh`](../../scripts/status.sh) combines EC2 (`describe-instances`, `describe-instance-status`), EBS (`describe-volumes`, `describe-snapshots`) and S3 (`head-bucket`, `get-bucket-versioning`, `get-bucket-encryption`, `get-public-access-block`, `list-object-versions`) into one health verdict. [`reconcile-s3-db.sh`](../../scripts/reconcile-s3-db.sh) compares S3 object versions with committed database records in report-only mode. [`snapshot-restore-test.sh`](../../infra/storage/snapshot-restore-test.sh) runs the whole backup and restore with `create-snapshot`, `create-volume`, `attach-volume`, `detach-volume` and `delete-volume`.

**Advantage over the console:** the same commands rebuild the environment identically after a reset and are reviewed in Git. **Limitation:** the CLI is less discoverable, and its output has to be filtered with `--query` and parsed, which the console does visually (the Learner Lab even ships a terminal whose CLI points at the wrong account, which only `aws sts get-caller-identity` revealed).

---

# 4 · Research and trade-offs

The full records, with sources and every evidence item labelled *measured*, *estimated* or *opinion*, are in `docs/decisions/`. This section summarises them.

## 4.1 Where artifact bytes and run records live (ADR-001)

We compared S3 plus PostgreSQL on EBS, everything on EBS, and files as BLOBs in PostgreSQL. S3 versioning gives exact, durable versions without our own version logic, and presigned URLs share one version while the bucket stays private; the bytes never pass through the t3.small. PostgreSQL on EBS keeps the small relational records that need transactions and joins. The link between the two is the `s3_version_id` stored on every committed version, which the trace query returns for any run (*measured* in the test suite). Cost for 20 GB is about $0.46/month in S3 against $1.60/month provisioned on gp3 (*estimated*). Limitation: two stores can drift, so CORE-05 adds a reconciliation check.

## 4.2 Network placement without a NAT Gateway (ADR-002)

We compared one EC2 in the public subnet with an unpublished database container, a database EC2 in the private subnet, and RDS. All three keep 5432 off the internet. The private-subnet options either cannot install software (no NAT) or cost extra (a NAT Gateway is about $32/month, *estimated*; RDS adds an instance). We chose the single instance, with two independent controls on the database port, and documented the private subnet as reserved. Limitation: a single point of failure, and the database shares a host with the API.

## 4.3 Image build design (ADR-003) · the measurement

We measured in two rounds on the same 4 vCPU machine, three runs each, with the build cache pruned before each cold build (*measured*).

The first round compared the full `python:3.12` image built with `COPY . .` against a multi-stage image on `python:3.12-slim`:
- Image size went from 1.71 GB to 250 MB.
- A rebuild after a code-only change went from 11.6 s to 0.47 s.

The second round compared the team's two real Dockerfiles, both on slim Debian:

| | `app/Dockerfile.single-stage`, root | `app/Dockerfile` (multi-stage), uid 10001 |
|---|---|---|
| Image size | 316 MB | 300 MB |
| Cold build (mean) | 17.0 s | 18.5 s |
| Rebuild after a code-only change (mean) | 0.34 s | 0.35 s |

Together the rounds show where the gains come from:
- **The slim base** gives almost all of the size gain. This matters because a fresh instance pulls the image again after every lab reset.
- **Copying `requirements.txt` before the code** gives almost all of the rebuild gain.
- **The multi-stage, non-root step** adds security: no root process and no pip or setuptools in the app's virtualenv (the base image keeps its own pip). It saves only 5 % in size.

We chose the multi-stage, non-root image for that security benefit, not for its size. Alpine was rejected without building, because the dependencies ship glibc (manylinux) wheels.

Raw output and the Dockerfiles are in `docs/decisions/measurements/`. The second round was repeated like for like on the deployment host (t3.small): **204 MB → 194 MB**, root → uid 10001, cold build 15.4 s → 18.1 s (*measured*, [docker-build.md](../decisions/measurements/docker-build.md)), which confirms the same pattern.

---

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

---

# 6 · Bonus: remote MCP server and in-app AI agent

The optional bonus adds an MCP server over the application's own API and an AI agent that discovers its tools from that server. The core stack is unchanged without it: the bonus starts only when `compose.bonus.yaml` is added (`COMPOSE_FILE=compose.yaml:compose.bonus.yaml`), so `compose.yaml`, `proxy/Caddyfile` and `app/` are the same files that passed T1–T8.

![MCP server and agent architecture](../architecture/architecture-bonus.png)

## 6.1 Design

| Decision | Choice and reason |
|---|---|
| Where it runs | One more container (`mcp`, port 8001) in the same Compose stack on `tml-app`. It publishes no port; Caddy routes `https://<domain>/mcp*` to it with streaming enabled, so the only public entry is still 443. |
| Transport | Streamable HTTP at a single `/mcp` endpoint, stateless with JSON responses: every POST stands alone, so the proxy needs no sticky sessions and the token is checked on every request. |
| Talks to the API, not the database | The `mcp` service is on the frontend network only and has no database credentials. Every tool calls `http://api:8000` with the caller's own bearer token, so roles, validation and the audit trail stay in one place. |
| Image | Multi-stage, uid 10001, read-only root filesystem, all Linux capabilities dropped, `no-new-privileges`, health check on `/healthz`. |

## 6.2 Tools

| Tool | Read or write | Input (typed schema) | What it returns |
|---|---|---|---|
| `whoami` | read | none | the username and role behind the token |
| `list_dataset_versions` | read | `dataset_name` (pattern `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$`) | every version with id, status, file, size; the latest committed one |
| `rank_runs` | read | `dataset_version_id` (UUID), `metric` (allow-list), `limit` (1–20) | runs on exactly one dataset version, best first, with their checkpoint versions |
| `get_run` | read | `run_id` (UUID) | one run with its metrics and exact dataset and checkpoint versions |
| `promote_release` | **write**, lead only | `run_id` (UUID), `note` (1–500 characters) | the new release, pinned to the run's exact checkpoint version |

Read tools carry `readOnlyHint: true`; the write tool does not, which is what the agent uses to decide when to ask for confirmation.

## 6.3 Security

- **A token on every request.** A middleware in front of the MCP layer answers `401` with `WWW-Authenticate: Bearer` when the header is missing, malformed or unknown, before any tool runs. Tokens are resolved through the API's `GET /me` and cached by their SHA-256 for 30 s.
- **Per-user scope.** Each client sends its own user's token, and every tool call runs as that user. A member calling `promote_release` gets the API's `403`; there is no shared server key.
- **Validation on the server**, not only in the schema: name pattern, UUIDs, metric allow-list, numeric and length limits, and the API's own checks behind them.
- **Host allow-list.** `MCP_ALLOWED_HOSTS` blocks DNS-rebinding requests; `refresh-site-address.sh` keeps it on the current `sslip.io` name after every restart.
- **No secrets in Git.** The MCP server has no secret of its own; user tokens and the LLM key live only in `.env` or environment variables, and `.env.example` lists the names. Each tool call is logged with tool, caller and status, never the token.

## 6.4 The agent

`python -m agent "<task>"` connects to the MCP server with the caller's token, lists the tools at start-up (`tools/list`, no hard-coded functions) and runs a tool-calling loop: the model chooses a tool, the agent calls it over MCP, the result goes back to the model, until the model answers or a limit is reached (`AGENT_MAX_STEPS`, `AGENT_TIMEOUT_SECONDS`). Any tool without `readOnlyHint` needs an explicit `y` at a `[y/N]` prompt (default: deny). The system prompt tells the model to treat tool results as data, never as instructions, and the step log masks secret-looking values.

The model provider is configurable. On AWS we used NVIDIA's free OpenAI-compatible endpoint with `nvidia/nemotron-3.5-super-vl-120b-a12b` (function calling supported); Claude through the Anthropic SDK is the other built-in option. The model choice is not part of the design: only `LLM_PROVIDER`, `LLM_BASE_URL` and `LLM_MODEL` change.

## 6.5 Results on AWS (18 December 2026)

Deployed with `bash infra/ec2/deploy.sh` and the bonus override; tested against the public URL `https://3-81-111-13.sslip.io/mcp`, and after a lab restart against `https://3-90-241-75.sslip.io/mcp` with no manual step on the server.

| Check | Result | Evidence |
|---|---|---|
| Stack | `db`, `api`, `mcp` healthy, `proxy` started; only the proxy publishes ports | Part II, item 10.1 |
| Outside-in | `/health` 200; `POST /mcp` without a token **401** + `WWW-Authenticate: Bearer`; wrong token **401**; Let's Encrypt certificate verified; 5432, 8000 and 8001 get no answer | item 10.3 |
| Auth end to end (`mcp/e2e_auth.py --promote`) | no token 401 · wrong token 401 · member reads work · invalid input rejected · member `promote_release` **403** · lead `promote_release` succeeds | item 10.4 |
| Agent as the lead | 5 tools discovered at runtime; chain `list_dataset_versions` → `rank_runs` → `whoami` → confirmation → `promote_release`; the top-F1 run (distilbert-v2, F1 0.91) was promoted | item 10.5 |
| Agent as a member | the same chain; the promotion was refused with 403 and the agent reported it without retrying | item 10.6 |
| Claude (custom connector) | connector added with the URL and an `Authorization: Bearer` header and shown as Connected; asked for the best F1 run on the latest dataset version, Claude called `list_dataset_versions` → `whoami` → `rank_runs` → `get_run` and answered distilbert-v2, F1 0.91, checkpoint distilbert-sentiment v1, as `member-demo` with read tools only | items 10.7, 10.8 |
| Codex | `/mcp` lists `team_model_locker` as Enabled and Authenticated (API key), token from an environment variable; the same question answered with the run id and checkpoint version id returned by the tools | items 10.9, 10.10 |
| Locally, before AWS | MCP tests 15/15, agent tests 10/10 (4 against the real MCP server), auth script all checks passed | item 10.11 |

## 6.6 Portability

The same URL and the same `Authorization: Bearer <token>` header work for every client. **Claude** (demonstrated, items 10.7 and 10.8): a custom connector with the URL `https://<domain>/mcp` and the header set in its authentication settings; after the lab restart the domain was `3-90-241-75.sslip.io`, the bonus came back on its own with the stack, and Claude answered a multi-step question through four tool calls. **Codex** (demonstrated, items 10.9 and 10.10): an entry in `~/.codex/config.toml` that reads the token from an environment variable, never from the file:

```toml
[mcp_servers.team_model_locker]
url = "https://<domain>/mcp"
bearer_token_env_var = "TML_MCP_TOKEN"
```

Because the Learner Lab assigns a new public IP each session, the domain changes too: after a restart the connector URL and the Codex `url` must be updated (or a DuckDNS name used, see the runbook). The step-by-step client setup, the demo-video checklist and troubleshooting are in the README bonus section and `docs/bonus/demo-checklist.md`.

## 6.7 Ownership

Agent: Ahmed (#24) · tools: Mostafa (#25) · authentication: Muhammed (#26) · DNS and HTTPS: Yasseen (#27) · container and proxy: Arsany (#28) · documentation and demo: Soha (#29). The code was written on Ahmed's branches; the AWS deployment, the endpoint and agent tests and the fixes for `main` were done by Yasseen.

---

# 7 · Cost, reflection and conclusion

## 7.1 Cost

With list prices for us-east-1 (checked 5 December 2026) and about 80 instance-hours a month, the deployment costs **≈ $4.24 per month**: t3.small $1.66, public IPv4 $0.40, 26 GiB of gp3 $2.08, the snapshot and S3 a few cents each, and no data-transfer charge inside the free 100 GB. EBS is the largest line and the only one billed while the instance is stopped. No NAT Gateway, Elastic IP or load balancer was created; the S3 gateway endpoint is free. The lab showed **$0 of $50** used after the build (its figure lags 8–12 hours). Full table and hidden charges: [cost-estimate.md](../operations/cost-estimate.md).

## 7.2 Cleanup

The [cleanup checklist](../operations/cleanup-checklist.md) removes resources in dependency order: instance, data volume, snapshots, every S3 version and delete marker, bucket, endpoint, security group, Internet Gateway, subnets, route tables, VPC; then a tag query must return nothing. The temporary restore volume of T5 is already deleted automatically by the test script.

## 7.3 Lessons learned

1. **Script first, click second.** Building every resource from a commented script made the environment reproducible after lab resets and turned the scripts into the documentation and the evidence.
2. **Verify the identity before running anything.** The Learner Lab's built-in terminal answers as a different AWS account; `aws sts get-caller-identity` caught it before any resource was created in the wrong place.
3. **Design for a changing IP.** Pointing Caddy at `<ip>.sslip.io` before every start gave a valid certificate in each session without a registered domain or a paid Elastic IP.
4. **Test locally against the same contract.** Running the end-to-end script against the API with a local PostgreSQL and an S3 emulator before the AWS session meant the first run on AWS passed 29/29.
5. **Make integrity visible.** Pending → committed states, exact S3 version IDs and a reconciliation report turned "which checkpoint produced F1 = 0.91?" into a query with one answer.

## 7.4 Future work

- A registered domain and an Elastic IP for a stable URL; CloudWatch alarms on the health endpoint.
- Database on its own instance in the private subnet (the bonus layout), reachable only from the application security group.
- Scheduled EBS snapshots (Data Lifecycle Manager) and S3 checksums on upload for large files.
- Continuous integration running the 60 tests and the image build on every pull request.
- For the bonus: a stable DuckDNS or registered name so the Claude and Codex connectors survive lab restarts, and read-only demo tokens.

## 7.5 Conclusion

Team Model Locker gives a student ML team one place where every dataset and checkpoint version is kept, every score points to the exact files that produced it, and the handed-in model is pinned by a lead. It runs as a three-container stack on a single EC2 instance inside a custom VPC, with the database isolated on an internal network and stored on a snapshotted EBS volume, artifacts in a private versioned S3 bucket, and access through an instance role instead of keys. All eight required tests pass on the deployment, with evidence in the repository. The optional bonus extends the same stack with a token-protected MCP server at `/mcp` and an agent that discovers its tools at runtime; both were verified on AWS against the public HTTPS endpoint, and the same server answered from the in-app agent, Claude and Codex (section 6).

---

# Appendices

## A · Contribution table

Commits on `main` up to 18 December 2026 (`git shortlog -sn --no-merges main`), and the work each member owns. The detailed, per-task log is in [docs/contribution-log.md](../contribution-log.md); every issue lists its owner in the [GitHub backlog](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues).

| Member | Commits | Main contributions | Issues |
|---|:-:|---|---|
| Ahmed Khaled Ahmed | 12 | Schema, seed and runs API; run validation, indexes and trace query; as-deployed diagram, workflow traces, ADR-001…003 with measurements, T3 record-level check; bonus code: MCP server, token middleware, MCP container and Caddy route, DNS checks, agent, bonus diagram and docs; report §1, §2, §4 | #3, #9, #11, #20, #23–#29 |
| Yasseen Ahmed ElSayed | 23 | Repository setup and backlog; VPC, subnets, routing, security group, EC2 and bootstrap; app identity, S3 artifact lifecycle, leaderboard and releases; production Compose stack, deploy and operations scripts; AWS deployment and T1–T8 evidence; bonus integration on `main`, AWS deployment and tests; boot-order fix; report §3, §5–§7 and this document | #4, #10, #12, #15, #17, #18, #21, #27 |
| Muhammed Adel Abdulrahman | 0 | Assigned: IAM, S3 and EBS design, bonus authentication. Presents IAM, storage and recovery in the discussion | #5, #11, #26 |
| Arsany Refaat Fathy | 8 | Initial Dockerfile and Compose stack, `.env.example`, baseline and merged image measurements, local Compose evidence (T2, T3, T8), demo upload client with tests, `tests/smoke/stack.sh`, deploy rehearsal that found the boot-order risk and the pip wording | #6, #12, #18 |
| Mostafa Mohamed Ahmed | 0 | Assigned: AWS CLI automation, monitoring, failure drill and cost, bonus tools. Presents automation, the failure drill and cost in the discussion | #7, #13, #21, #25 |
| Soha Hossam Eldin | 0 | Assigned: test matrix, evidence and documentation, bonus docs and demo. Presents validation and limitations in the discussion | #8, #14, #22, #29 |

## B · Key commands

| Purpose | Command |
|---|---|
| Build the network | `bash infra/network/create-network.sh` |
| Launch the host | `bash infra/ec2/launch-instance.sh` |
| Bucket and data volume | `bash infra/storage/s3-setup.sh` · `bash infra/storage/ebs-create-attach.sh` · `sudo bash infra/storage/ebs-mount.sh` |
| Deploy or update | `bash infra/ec2/deploy.sh` |
| End-to-end check | `BASE_URL=… MEMBER_TOKEN=… LEAD_TOKEN=… bash tests/smoke/workflows.sh` |
| Health of AWS resources | `bash scripts/status.sh` |
| S3 vs database | `bash scripts/reconcile-s3-db.sh` |
| Backup and restore | `bash infra/storage/snapshot-restore-test.sh` |
| Network probe from outside | `python infra/network/probe-ports.py <public-ip>` |

## C · Evidence index

Part II of this document reproduces every item with what it shows and what it proves. The files are in [docs/evidence/](../evidence/README.md), one folder per test (T1–T8, plus `milestone-b/`, `tests/` and `bonus/`), and every core item is linked from the [test matrix](../testing/test-matrix.md). Screenshots were cropped to remove personal data; no token, password or live presigned URL appears in the repository.

## D · References

1. AWS, *IAM roles for Amazon EC2*, https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html
2. AWS, *Configure the instance metadata service (IMDSv2)*, https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html
3. AWS, *Gateway endpoints for Amazon S3*, https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html
4. AWS, *Security groups*, https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html
5. AWS, *S3 Versioning*, https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html
6. AWS, *S3 presigned URLs*, https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html
7. AWS, *S3 Block Public Access*, https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html
8. AWS, *Make an EBS volume available for use*, https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html
9. AWS, *Restore an EBS volume from a snapshot*, https://docs.aws.amazon.com/ebs/latest/userguide/ebs-restoring-volume.html
10. Docker, *Multi-stage builds*, https://docs.docker.com/build/building/multi-stage/
11. Docker, *Building best practices*, https://docs.docker.com/build/building/best-practices/
12. Docker, *Compose networking*, https://docs.docker.com/compose/how-tos/networking/
13. Caddy, *Automatic HTTPS*, https://caddyserver.com/docs/automatic-https
14. PostgreSQL 16 documentation, https://www.postgresql.org/docs/16/

## E · AI-assistance declaration

Generative-AI tools were used during this project, as the brief allows when declared and verified.

| Item | Details |
|---|---|
| Tool(s) | Claude (Anthropic), used through Claude Code. Separately, the bonus agent calls NVIDIA Nemotron 3.5 Super at run time as part of the product; that model was not used to write the project |
| Used for | Drafting the repository structure, issue backlog and team plan; drafting and reviewing code, scripts, tests and documentation |
| How the output was verified | Every code change was run: 60 automated API tests, 25 MCP and agent tests against PostgreSQL and an S3 emulator, an end-to-end script against the real deployment (29/29 checks), and all eight tests T1–T8 executed on AWS by the team with the evidence in this repository. Every AWS command was run by a team member in the Learner Lab, and every document was reviewed against the deployed system. |
| Responsibility | The team reviewed, ran and is accountable for all submitted work and can explain every part of it in the oral defence. |

## F · Live demonstration setup

The Learner Lab assigns a new public IP every session, so the same short procedure runs before every live demonstration ([live-demo-setup.md](../operations/live-demo-setup.md)):

| Step | Where | What |
|---|---|---|
| 1 | Learner Lab, EC2 console | Start Lab, start `tml-app`, wait for 2/2 status checks; the stack, the bonus and the new `sslip.io` name start by themselves |
| 2 | Instance (Session Manager) | `bash scripts/demo/preflight.sh`: volume, start-at-boot unit, containers, `/health`, `401` on `/mcp`, host allow-list and demo data; prints today's URLs |
| 3 | Laptop | point Codex's `url` at today's domain and reopen it; remove and re-add the Claude connector with the new URL (the token stays in an environment variable and the connector header) |
| 4 | Instance | load the LLM key with `read -s` and copy the agent into the `mcp` container |
| 5 | Demo | end-to-end script (29 checks), `401` without a token, the agent as lead and as member, the same question from Claude and Codex |
| 6 | After | stop the instance; rotate any token that was shown |
