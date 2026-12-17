# 2 · Architecture

*Draft by Ahmed Khaled Ahmed (CORE-01, #9), network paragraphs to be checked by Yasseen.*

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
