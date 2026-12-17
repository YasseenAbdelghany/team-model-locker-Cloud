# 4 · Research and trade-offs

*Draft by Ahmed Khaled Ahmed (CORE-01, #9); measurement method to be reviewed with Arsany.*

The full records, with sources and every evidence item labelled *measured*, *estimated* or *opinion*, are in `docs/decisions/`. This section summarises them.

## 4.1 Where artifact bytes and run records live (ADR-001)

We compared S3 plus PostgreSQL on EBS, everything on EBS, and files as BLOBs in PostgreSQL. S3 versioning gives exact, durable versions without our own version logic, and presigned URLs share one version while the bucket stays private; the bytes never pass through the t3.small. PostgreSQL on EBS keeps the small relational records that need transactions and joins. The link between the two is the `s3_version_id` stored on every committed version, which the trace query returns for any run (*measured* in the test suite). Cost for 20 GB is about $0.46/month in S3 against $1.60/month provisioned on gp3 (*estimated*). Limitation: two stores can drift, so CORE-05 adds a reconciliation check.

## 4.2 Network placement without a NAT Gateway (ADR-002)

We compared one EC2 in the public subnet with an unpublished database container, a database EC2 in the private subnet, and RDS. All three keep 5432 off the internet. The private-subnet options either cannot install software (no NAT) or cost extra (a NAT Gateway is about $32/month, *estimated*; RDS adds an instance). We chose the single instance, with two independent controls on the database port, and documented the private subnet as reserved. Limitation: a single point of failure, and the database shares a host with the API.

## 4.3 Image build design (ADR-003) · the measurement

We built this repository's API twice, on the same machine, three runs each (*measured*):

| | Single-stage `python:3.12`, root | Multi-stage `python:3.12-slim`, uid 10001 |
|---|---|---|
| Image size | 1.71 GB | 250 MB |
| Cold build (mean) | 32.7 s | 14.9 s |
| Rebuild after a code-only change (mean) | 11.6 s | 0.47 s |

Method: base images pre-pulled, build cache pruned before each cold build, a one-line comment appended for the code-only rebuild; raw output and both Dockerfiles in `docs/decisions/measurements/`. The multi-stage image is 6.8 times smaller, which matters because a fresh instance pulls it again after a lab reset, and it never runs as root. Alpine was rejected without building because the dependencies ship glibc (manylinux) wheels. The comparison was repeated like for like on the deployment host (t3.small) with the repository's slim single-stage baseline and the final Dockerfile: **204 MB → 194 MB**, root → uid 10001, cold build 15.4 s → 18.1 s (*measured*, [docker-build.md](../decisions/measurements/docker-build.md)). Most of the size gain above comes from the slim base and a narrow build context; multi-stage then removes packaging tools and root from the runtime image.
