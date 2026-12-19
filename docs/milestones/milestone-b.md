# Team Model Locker

**Milestone B · Technical checkpoint**

CSE363 Cloud Computing · Faculty of Computer Science & Engineering, Alamein International University

| # | Member | Lead area |
|---|---|---|
| 1 | Ahmed Khaled Ahmed | Solution architect / researcher |
| 2 | Yasseen Ahmed ElSayed | AWS compute and networking |
| 3 | Muhammed Adel Abdulrahman | Identity and storage |
| 4 | Arsany Refaat Fathy | Docker and deployment |
| 5 | Mostafa Mohamed Ahmed | Automation and cost |
| 6 | Soha Hossam Eldin | Testing and documentation |

**Repository:** https://github.com/YasseenAbdelghany/team-model-locker-Cloud · **Checkpoint evidence recorded:** 17 December 2026

---

# Checkpoint summary

The brief asks Milestone B for a working local multi-container system, the initial Dockerfile and Compose file, evidence of the EC2 and VPC setup, a small vertical slice (a request reaches the application and data is created and retrieved), and the remaining access restrictions and technical risks. Every item is below, with the file that proves it.

| Milestone B item | What we showed | Evidence |
|---|---|---|
| Working local multi-container system | `api` (FastAPI) and `db` (PostgreSQL 16) started with Docker Compose, both **healthy**; `/health` 200; the database port not published to the host; data kept across `down`/`up` | [compose-integration.md](../evidence/milestone-b/compose-integration.md) |
| Initial Dockerfile and Compose file | `app/Dockerfile`, `compose.yaml` and `.env.example` (no secrets), commit [734be7f](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/commit/734be7f) by Arsany (B-04, #6) | [app/Dockerfile](../../app/Dockerfile) · [compose.yaml](../../compose.yaml) |
| EC2 and VPC setup | Custom VPC `10.20.0.0/16` with a public and a private subnet, Internet Gateway, route tables, S3 gateway endpoint; security group with 443/80 public and SSH from one /32; `t3.small` Amazon Linux 2023 with IMDSv2 and LabRole; Docker installed by the bootstrap | section 2 below · [network.md](../infrastructure/network.md) · [ec2.md](../infrastructure/ec2.md) |
| Vertical slice | `POST /runs` 201 → `GET /runs/{id}` 200 with the same body → a wrong-kind version refused with 409 → the rows in PostgreSQL | section 3 below |
| Restrictions and risks | Learner Lab limits and the technical risks we were tracking, with the planned mitigation | section 4 below |

## 1 · Local multi-container system

Real `app/Dockerfile` + `compose.yaml` + `.env.example` (copied to `.env`), Docker Desktop (Engine 29.9.3, Compose 5.7.0), run by Arsany on 17 December 2026.

| Check | Result |
|---|---|
| `docker compose up -d --build` | `api` and `db` both **healthy**, about 80 s including the first build |
| `curl localhost:8000/health` | `{"status":"ok"}`, HTTP 200 |
| Database not published | `docker compose ps` shows `5432/tcp` only, with no host mapping |
| `POST /runs` with the two seeded versions | 201, returns a run id |
| `GET /runs/<id>` | 200, the same body |
| Row in PostgreSQL | `select id, name from runs` returns the run |
| `docker compose down`, then `up -d` (volume kept) | the same run is returned |
| `docker compose stop db` | `/health` 503 at once; `api` reported unhealthy about 62 s later |
| `docker compose start db` | `/health` 200 again, `api` healthy 85 s after the restart |
| No token / wrong token on `/runs` | 401 `missing bearer token` / 401 `invalid bearer token` |

---

## 2 · EC2 and VPC setup

Built with `infra/network/create-network.sh` and `infra/ec2/launch-instance.sh` from CloudShell (account 607799084840, us-east-1) by Yasseen (B-02, #4).

**VPC resource map:** `tml-vpc` with `tml-public-1a` and `tml-private-1a`, the public route table to the Internet Gateway, the private route table with no internet route, and the S3 gateway endpoint.

![VPC resource map](../evidence/milestone-b/2026-12-17_vpc-resource-map_yasseen.png)

**Security group `tml-web-sg`:** 443 and 80 from anywhere, SSH 22 from a single /32, and no rule for 5432 (PostgreSQL) or 8000 (API).

![Security group inbound rules](../evidence/milestone-b/2026-12-17_security-group-rules_yasseen.png)

**Instance `tml-app`:** `t3.small` in `us-east-1a`, public subnet, IAM role LabRole, IMDSv2 required.

![EC2 instance details](../evidence/milestone-b/2026-12-17_instance-details_yasseen.png)

**Bootstrap and host check:** SSH from the authorized source, Docker Compose v5.8.1 and buildx v0.39.1 installed by the user-data script, a metadata request without a token rejected (401), the instance acting as `assumed-role/LabRole`, no credentials file on disk.

<div class="pair"><img src="../evidence/milestone-b/2026-12-17_ec2-ssh-docker_yasseen.png" alt="SSH and Docker bootstrap"><img src="../evidence/milestone-b/2026-12-17_host-check_yasseen.webp" alt="Host check"></div>

## 3 · Vertical slice: a request creates data and it is retrieved {: .newpage }

Schema, synthetic seed and run endpoints by Ahmed (B-01, #3, commit [1c0b9b0](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/commit/1c0b9b0)). The request reaches the API, the run is stored in PostgreSQL and read back.

```text
$ curl -s -X POST http://localhost:8000/runs -H "Content-Type: application/json" \
    -d '{"name":"baseline","dataset_version_id":"1111…","checkpoint_version_id":"2222…","metrics":{"f1":0.91,"accuracy":0.93}}'
{"id":"510e8033-…","name":"baseline","dataset_version":{"artifact":"sentiment-reviews","version":1,…},
 "checkpoint_version":{"artifact":"distilbert-sentiment","version":1,…},"metrics":{"f1":0.91,"accuracy":0.93},…}
HTTP 201

$ curl -s http://localhost:8000/runs/510e8033-…
{ …the same body… }
HTTP 200

$ # the checkpoint version used as the dataset (wrong kind)
{"detail":"version 2222… is a checkpoint, expected a dataset"}
HTTP 409

$ psql … -c "SELECT id, name, dataset_version_id, checkpoint_version_id FROM runs"
 510e8033-… | baseline | 1111… | 2222…   (1 row)
 run_metrics: accuracy 0.93 · f1 0.91
```

Full output: [2026-12-17_runs-vertical-slice_ahmed.txt](../evidence/milestone-b/2026-12-17_runs-vertical-slice_ahmed.txt).

## 4 · Remaining access restrictions and technical risks {: .newpage }

What we identified at the checkpoint, the mitigation we planned, and where it stands now (the full register is [risk-register.md](../operations/risk-register.md)).

| Restriction or risk | Plan at the checkpoint | Outcome |
|---|---|---|
| Learner Lab blocks creating IAM users, roles and policies | Use the pre-provisioned LabInstanceProfile (LabRole); build the IAM matrix on it; record an `iam:CreateUser` denial | Done: LabRole on the instance, AccessDenied recorded (T6) |
| New public IP after every lab restart | Point Caddy at `<ip>.sslip.io` before every start | Done: `refresh-site-address.sh` in the systemd unit; stop/start test passed |
| 4-hour sessions stop the instance | Restart policies and a systemd unit; all work in Git | Done: the stack returns by itself |
| No NAT Gateway: a private-subnet host cannot pull images | Run the Compose stack in the public subnet; keep the database unpublished and off the internet (ADR-002) | Done: database on an internal Compose network, no SG rule for 5432 |
| Presigned URLs die with the session credentials | Short 15-minute links, generated on demand | Done |
| Snapshot restore might be blocked by the lab | Test early | Works with LabRole: restored and verified (T5) |
| Tampered or partial uploads accepted as versions | Pending → committed after checking the exact S3 version, size and SHA-256 | Done: tampered upload refused with 409 and stored as `failed` |
| Database files lost with the container | Bind-mount PostgreSQL data from a separate EBS volume at `/data` | Done: data survives recreation and stop/start (T3) |
| Lab credit | Cost estimate (≈ $4.24/month), stop the instance when idle | Monitored: $0 of $50 used |

**Next after the checkpoint (delivered in Milestone C):** S3 artifact lifecycle and leaderboard, the Caddy HTTPS proxy, the multi-stage non-root image, EBS and S3 integration on EC2, T1–T8 on AWS, the report and the optional MCP bonus.
