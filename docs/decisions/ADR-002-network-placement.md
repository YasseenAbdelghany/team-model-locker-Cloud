# ADR-002 · One EC2 in the public subnet; the private subnet stays empty without NAT

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-12-17 |
| **Author** | Ahmed Khaled Ahmed |
| **Reviewed by** | Yasseen (network) · pending, comment on #9 |

## Decision question

Where should the API and the database run in the VPC, and what does the private subnet add when there is no NAT Gateway?

## Alternatives

| Option | Fair description |
|---|---|
| A · One EC2 in the public subnet, database as an unpublished container | Caddy publishes 80/443 only; `api` and `db` sit on an internal Compose network; the SG has no rule for 8000 or 5432. The private subnet exists with a local-only route table. |
| B · Database on a second EC2 in the private subnet | No public IP; the SG allows 5432 only from the app SG. |
| C · Amazon RDS for PostgreSQL in private subnets | Managed database, automated backups. |

## Criteria

Reachability from the internet, blast radius, ability to install and patch without NAT, cost against the lab budget, effort, lab permissions.

## Evidence

| Criterion | A | B | C | Type |
|---|---|---|---|---|
| 5432 and 8000 reachable from the internet | No: from outside the VPC, 22 (source not in the allow list), 5432 and 8000 time out (dropped by the SG); 80 and 443 reach the host | No: private subnet, no route from the IGW | No | **measured** for A on EC2 `tml-app`, 2026-12-17 ([T6 probe](../evidence/T6/2026-12-17_sg-boundary-probe_yasseen.txt), Yasseen); B and C opinion |
| Installing Docker and pulling images | Works through the IGW | A private instance without NAT cannot `dnf install` or `docker pull`; needs a prepared AMI or image tarballs fetched from S3 through the gateway endpoint | Not needed | source (1), (2) |
| Extra monthly cost | $0 | +1 instance ≈ $15 (t3.small) | db.t3.micro ≈ $12–15 + storage | estimated, us-east-1 list prices |
| NAT Gateway to fix B's installs | — | ≈ $0.045/h ≈ $32/month, most of a $50 lab budget | — | estimated, source (3) |
| Blast radius if the host is compromised | Database is on the same host | Database separated | Separated, managed | opinion |
| Lab permissions | Allowed | Allowed | May be restricted in Learner Lab | opinion, to confirm |

What the private subnet adds without NAT: a place with **no route to or from the internet** for a future internal tier, and S3 access through the free gateway endpoint. It does **not** give outbound internet, so anything placed there must be self-contained.

## Sources

1. AWS, *Gateway endpoints for Amazon S3*, https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html
2. AWS, *NAT gateways*, https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html
3. AWS, *Amazon VPC pricing*, https://aws.amazon.com/vpc/pricing/
4. Docker, *Networking in Compose*, https://docs.docker.com/compose/how-tos/networking/

## Choice and justification

**A** for the course deployment: it meets "the database is never exposed" with two independent controls (no SG rule, nothing published) at zero extra cost, and keeps one instance to start after every lab reset. The private subnet is created and documented honestly as reserved, with dashed outlines on the diagram.

## Limitations

- The T6 probe ran before the Compose stack was started, so 80/443 answered "refused" (host reached, nothing listening). It proves the security-group boundary; the probe should be repeated with the stack up, and from inside the VPC for the private subnet.

- One instance is a single point of failure; there is no high availability.
- If the instance were compromised, so would be the database; B or C separate them.
- With a real budget, or a NAT Gateway approved by the instructor, B or C would be the better choice.
