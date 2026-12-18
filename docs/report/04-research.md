# 4 · Research and trade-offs

*Draft by Ahmed Khaled Ahmed (CORE-01, #9); measurement method to be reviewed with Arsany.*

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

