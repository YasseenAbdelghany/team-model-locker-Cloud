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
