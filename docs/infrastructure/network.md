# Network: VPC, subnets, routing and security group

**Owner:** Yasseen Ahmed ElSayed · **Issues:** [#4 B-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4), [#10 CORE-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) · **Requirements:** R1, R2 · **Test:** T6

Built on 2026-12-17 in the team's deployment account (Learner Lab, `us-east-1`) with [create-network.sh](../../infra/network/create-network.sh). Every resource is tagged `Project=team-model-locker`.

## Diagram

```mermaid
flowchart TB
    users(("Users and team<br/>on the internet"))

    subgraph vpc["tml-vpc · 10.20.0.0/16 · us-east-1"]
        igw["tml-igw · Internet Gateway"]
        s3ep["tml-s3-endpoint<br/>S3 gateway endpoint"]

        subgraph pub["tml-public-1a · 10.20.1.0/24 · us-east-1a"]
            ec2["tml-app · EC2 t3.small<br/>private 10.20.1.12 · public IP per session<br/>security group tml-web-sg"]
        end

        subgraph priv["tml-private-1a · 10.20.2.0/24 · us-east-1a<br/>no route to the IGW · no NAT"]
            reserved["Reserved for internal-tier resources"]
        end
    end

    s3[("Amazon S3")]

    users -- "443, 80 from anywhere<br/>22 from team /32 only" --> igw
    igw --> ec2
    ec2 -- "S3 API through the route table's<br/>S3 prefix-list route" --> s3ep
    s3ep --> s3
```

The as-deployed AWS-icon diagram of the whole system is produced in [CORE-01](../architecture/README.md).

## Address plan

| Range | Name | Purpose | Why this size |
|---|---|---|---|
| `10.20.0.0/16` | `tml-vpc` | The whole project | 65,536 addresses leave room for more subnets and AZs; `10.20` avoids clashing with the default VPC (`172.31.0.0/16`) |
| `10.20.1.0/24` | `tml-public-1a` | EC2 host running the Compose stack | 251 usable addresses; one host today, room for more |
| `10.20.2.0/24` | `tml-private-1a` | Internal-tier resources (none yet) | Same size, so the layout is easy to read and extend |

Both subnets are in `us-east-1a`, the same AZ as the EBS data volume, because a volume can only attach to an instance in its own AZ.

## Resources

| Resource | Name | ID |
|---|---|---|
| VPC | `tml-vpc` | `vpc-07aa7b7205b7e8100` |
| Public subnet | `tml-public-1a` | `subnet-0cae21423b92e0927` |
| Private subnet | `tml-private-1a` | `subnet-0db94baa179114b8a` |
| Internet Gateway | `tml-igw` | `igw-018ed32b6fda348cc` |
| Public route table | `tml-public-rt` | `rtb-0943838244beea7ab` |
| Private route table | `tml-private-rt` | `rtb-0bbcfe46585741592` |
| Main route table (created by AWS with the VPC; `local` only, no subnet associated) | — | `rtb-05549039ddf892cf7` |
| S3 gateway endpoint | `tml-s3-endpoint` | `vpce-01977121e0aac81d5` |
| Security group | `tml-web-sg` | `sg-03910981795c96d35` |

## Route tables

| Route table | Associated with | Destination | Target | Meaning |
|---|---|---|---|---|
| `tml-public-rt` | public subnet | `10.20.0.0/16` | local | Traffic inside the VPC |
| | | `0.0.0.0/0` | `tml-igw` | **Internet access**: this is what makes the subnet public |
| | | S3 prefix list | `tml-s3-endpoint` | S3 traffic stays on the AWS network |
| `tml-private-rt` | private subnet | `10.20.0.0/16` | local | Traffic inside the VPC only |
| | | S3 prefix list | `tml-s3-endpoint` | S3 without internet access |

The private route table has **no `0.0.0.0/0` route and no NAT Gateway**, so nothing in that subnet can reach or be reached from the internet.

## Security group `tml-web-sg`

| Direction | Port | Source | Why |
|---|---|---|---|
| Inbound | 443/tcp | `0.0.0.0/0` | HTTPS to Caddy, the only public entry point of the application |
| Inbound | 80/tcp | `0.0.0.0/0` | Certificate validation by the certificate authority and redirect to HTTPS |
| Inbound | 22/tcp | Each team member's `/32`, one rule per person (`SSH-<name>`) | Administration only from known addresses; added with [allow-ssh.sh](../../infra/network/allow-ssh.sh) |
| Inbound | 5432/tcp | **no rule** | PostgreSQL is never reachable from outside; it is also never published by Compose |
| Inbound | 8000/tcp | **no rule** | The API is reached only through Caddy on 443 |
| Outbound | all | `0.0.0.0/0` | Default; the host must pull images and packages and call S3 |

SSH sources currently allowed: Yasseen (Learner Lab terminal, `34.211.x.x/32`). Teammates are added as they send their IPs.

## Traffic paths

| Path | Route |
|---|---|
| User → application | Internet → `tml-igw` → `tml-web-sg` (443) → EC2 → Caddy → `api:8000` on the Compose network → `db:5432` on the internal Compose network |
| Admin → host | Internet → `tml-igw` → `tml-web-sg` (22, team `/32` only) → sshd |
| API → S3 | EC2 → `tml-public-rt` S3 prefix-list route → `tml-s3-endpoint` → S3, signed with LabRole credentials |
| User → S3 (presigned URL) | Internet → S3 public endpoint directly, so the bucket policy must not restrict access to the endpoint |

## Why this design

| Decision | Reason |
|---|---|
| The Compose stack runs in the **public** subnet | Without a NAT Gateway, an instance in the private subnet could not pull images or packages. The brief's core design places the single EC2 host in the public subnet. |
| The database is still not public | Two layers: no security group rule for 5432, and Compose never publishes the port (internal network only). |
| A private subnet with no NAT | Documents where internal-tier resources go (for example a database host) and proves isolation; NAT would cost about $0.045/hour plus data charges. |
| S3 **gateway** endpoint | Free, keeps S3 traffic off the internet path, and works for both subnets. |

## Verification (T6)

| # | Path | Command | Expected | Actual (2026-12-17) | Result |
|---|---|---|---|---|---|
| 1 | **Allowed**: SSH from an authorized `/32` (Learner Lab terminal) | `ssh -i ~/.ssh/labsuser.pem ec2-user@54.161.56.181` | Login | Logged in to Amazon Linux 2023 ([screenshot](../evidence/milestone-b/2026-12-17_ec2-ssh-docker_yasseen.png)) | ✅ |
| 2 | **Blocked**: SSH from a source not in the list (laptop) | `python infra/network/probe-ports.py 54.161.56.181` | Timeout | Timeout after 6 s | ✅ |
| 3 | **Blocked**: PostgreSQL from the internet | same | Timeout | Timeout after 6 s | ✅ |
| 4 | **Blocked**: API port 8000 from the internet | same | Timeout | Timeout after 6 s | ✅ |
| 5 | Allowed by the SG, no service yet | same, ports 80 and 443 | Refused | Refused (host reached) | ✅ |
| 6 | **Allowed**: HTTPS to the application | `curl -sS https://54-161-56-181.sslip.io/health` | `200` | `{"status":"ok"}`, valid Let's Encrypt certificate; port 80 redirects (308) ([probe after deploy](../evidence/T6/2026-12-17_sg-probe-after-deploy_yasseen.txt)) | ✅ |

A blocked port **times out** because the security group silently drops the packet. A port the security group allows but nothing listens on is **refused** immediately by the host. Raw output: [docs/evidence/T6/2026-12-17_sg-boundary-probe_yasseen.txt](../evidence/T6/2026-12-17_sg-boundary-probe_yasseen.txt).

## Console evidence (2026-12-17)

| What it shows | File |
|---|---|
| VPC resource map: 2 subnets in us-east-1a, public and private route tables, IGW and S3 endpoint | [vpc-resource-map](../evidence/milestone-b/2026-12-17_vpc-resource-map_yasseen.png) |
| Security group inbound rules: 443 and 80 from anywhere, 22 from one `/32`, nothing for 5432 or 8000 | [security-group-rules](../evidence/milestone-b/2026-12-17_security-group-rules_yasseen.png) |
| Instance: t3.small, us-east-1a, `tml-public-1a`, IAM role `LabRole`, **IMDSv2 Required**, 3/3 status checks passed | [instance-details](../evidence/milestone-b/2026-12-17_instance-details_yasseen.png) |
| SSH from the authorized source and Docker working | [ec2-ssh-docker](../evidence/milestone-b/2026-12-17_ec2-ssh-docker_yasseen.png) |
| Host check: IMDSv1 rejected (401), LabRole identity, listening ports | [host-check](../evidence/milestone-b/2026-12-17_host-check_yasseen.webp) |

## Rebuild

```bash
bash infra/network/create-network.sh          # VPC, subnets, IGW, routes, endpoint, SG
bash infra/network/allow-ssh.sh <ip> <name>   # one per team member
bash infra/ec2/launch-instance.sh             # EC2 host, see ec2.md
bash infra/network/collect-evidence.sh        # text evidence of everything above
```
