# EC2 host

**Owner:** Yasseen Ahmed ElSayed · **Issues:** [#4 B-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4), [#10 CORE-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) · **Requirement:** R1

Launched on 2026-12-17 with [launch-instance.sh](../../infra/ec2/launch-instance.sh) and bootstrapped by [user-data.sh](../../infra/ec2/user-data.sh).

## Instance

| Setting | Value | Why |
|---|---|---|
| Name / ID | `tml-app` / `i-0823d6268542e125a` | |
| AMI | `ami-00f520ee0512d18fc`, Amazon Linux 2023 x86_64, resolved from the public SSM parameter `al2023-ami-kernel-default-x86_64` | AWS-maintained, Docker in its repositories, SSM agent and AWS CLI preinstalled |
| Instance type | `t3.small` (2 vCPU, 2 GiB) | Caddy + FastAPI + PostgreSQL plus image builds need more than the 1 GiB of a t3.micro; burstable credits suit a mostly idle demo; allowed in the Learner Lab (nano to large) |
| Region / AZ | `us-east-1` / `us-east-1a` | Lab-approved region; the `vockey` key pair exists only in us-east-1; same AZ as the EBS data volume |
| Subnet / private IP | `tml-public-1a` / `10.20.1.12` | See [network.md](network.md) |
| Security group | `tml-web-sg` | 443 and 80 open, 22 from team `/32` only |
| Metadata service | **IMDSv2 required** (`HttpTokens=required`) | Blocks token-less metadata requests, the classic SSRF path to instance credentials |
| IAM | `LabInstanceProfile` (role `LabRole`) | Temporary credentials delivered through IMDSv2; no access keys on the instance |
| Root volume | 16 GiB gp3, deleted with the instance | OS, Docker images and logs; application data lives on the separate EBS data volume (CORE-03) |
| Key pair | `vockey` (Learner Lab), plus each member's own public key in `authorized_keys` | Nobody shares a private key |

## Bootstrap (first boot)

[user-data.sh](../../infra/ec2/user-data.sh) runs once as root:

1. `dnf -y update`, then install `docker` and `git` from the AL2023 repositories.
2. Enable and start Docker at boot; add `ec2-user` to the `docker` group.
3. Install pinned Docker plugins that AL2023 does not package, each checked against its published SHA-256:
   Docker Compose **v5.8.1** and buildx **v0.39.1**.
4. Create `/opt/team-model-locker`, owned by `ec2-user`, for the repository.

Verified on 2026-12-17 from the Learner Lab terminal:

```text
$ docker compose version && docker buildx version && docker run --rm hello-world
Docker Compose version v5.8.1
github.com/docker/buildx v0.39.1 334b63fe2bb0f0e89a8fd067704a0d113f57ec25
Hello from Docker!
```

Host check on 2026-12-17 with [host-check.sh](../../infra/ec2/host-check.sh) ([screenshot](../evidence/milestone-b/2026-12-17_host-check_yasseen.webp)):

| Check | Result |
|---|---|
| OS | Amazon Linux 2023.12.20261217 |
| Docker / Compose / buildx | 25.0.14 / v5.8.1 / v0.39.1; Docker `enabled` and `active` at boot; `ec2-user` in the `docker` group |
| IMDS request **without** a token | `HTTP 401`: IMDSv1 is rejected |
| IMDS request with a session token | `HTTP 200` |
| Identity from the instance | `assumed-role/LabRole/i-0823d6268542e125a`; `aws configure list` shows the `iam-role` source; no credentials file in `~/.aws` |
| Listening sockets | Only `sshd` on 22 (and containerd on 127.0.0.1); nothing on 80, 443, 5432 or 8000 yet |

## Deployment and start at boot (CORE-02, CORE-04)

[deploy.sh](../../infra/ec2/deploy.sh) runs as `ec2-user` in `/opt/team-model-locker`: it pulls `main`, creates `.env` once with random secrets (chmod 600, never committed), refuses to start unless the EBS volume is mounted at `/data`, points `SITE_ADDRESS` at this session's public IP, runs `docker compose up -d --build`, waits for the API to be healthy, and enables [model-locker.service](../../infra/ec2/model-locker.service).

The Learner Lab stops the instance when a session ends and starts it again with the next session, with a **new public IP**. Before every start, the unit runs [refresh-site-address.sh](../../infra/ec2/refresh-site-address.sh), which reads the IP from IMDSv2 and sets `SITE_ADDRESS=<ip-with-dashes>.sslip.io`. That free DNS name always resolves to the IP, so Caddy gets a new public certificate without registering a domain (Route 53 domain registration is blocked in the lab). Then `docker compose up -d` runs once Docker is up and `/data` is mounted.

Deployed on 2026-12-17 ([screenshot](../evidence/T2/2026-12-17_deploy-on-ec2_yasseen.png)): all three containers healthy, `https://54-161-56-181.sslip.io` served with a Let's Encrypt certificate, unit `enabled`.

**Stop/start test, 2026-12-18:** the instance was stopped from the console and started again. It came back as `100.30.214.72`, and with no command run on the server the app answered at `https://100-30-214-72.sslip.io/health` and `/docs` ([evidence](../evidence/T3/)). This proves the unit, the IP refresh, the EBS mount from `/etc/fstab` and the health-gated start order together.

## Access

| From | Command |
|---|---|
| Learner Lab terminal (its IP is in the SSH rules) | `ssh -i ~/.ssh/labsuser.pem ec2-user@<public-ip>` |
| A team member's laptop (their `/32` and public key added) | `ssh -i ~/.ssh/<their-key> ec2-user@<public-ip>` |
| Browser only | EC2 console → Connect → Session Manager (works through LabRole) |

## Public IP log

The public IPv4 address changes every time the lab starts the instance. Record it here each session and update the DNS name.

| Date | Session | Public IP | Recorded by |
|---|---|---|---|
| 2026-12-17 | 1 · launch | `54.161.56.181` | Yasseen |
| 2026-12-18 | 2 · after stop/start | `100.30.214.72` | Yasseen |
