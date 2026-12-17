# Appendices

## A · Contribution table

Commits on `main` up to 17 December 2026 (`git shortlog -sn --no-merges main`), and the work each member owns. The detailed, per-task log is in [docs/contribution-log.md](../contribution-log.md); every issue lists its owner in the [GitHub backlog](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues).

| Member | Commits | Main contributions | Issues |
|---|:-:|---|---|
| Ahmed Khaled Ahmed | 3 | Schema, seed and runs API; run validation, indexes and trace query; as-deployed diagram, workflow traces, ADR-001…003, report §1, §2, §4 | #3, #9, #20 |
| Yasseen Ahmed ElSayed | 15 | Repository setup and backlog; VPC, subnets, routing, security group, EC2 and bootstrap; app identity, S3 artifact lifecycle, leaderboard and releases; production Compose stack, deploy and operations scripts; AWS deployment and T1–T8 evidence; report §3, §5, §6 | #4, #10, #12, #15, #17, #18, #21 |
| Muhammed Adel Abdulrahman | — | *to be completed by the member* | #5, #11 |
| Arsany Refaat Fathy | 4 | Initial Dockerfile and Compose stack, `.env.example`, baseline image measurements, local Compose evidence (T2) | #6 |
| Mostafa Mohamed Ahmed | — | *to be completed by the member* | #7, #13, #21 |
| Soha Hossam Eldin | — | *to be completed by the member* | #8, #14, #22 |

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

All evidence is in [docs/evidence/](../evidence/README.md), one folder per test (T1–T8, plus `milestone-b/` and `tests/`), and every item is linked from the [test matrix](../testing/test-matrix.md). Screenshots were cropped to remove personal data; no token, password or live presigned URL appears in the repository.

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
| Tool(s) | *to be filled in by the team: name and version of each tool used* |
| Used for | Drafting the repository structure, issue backlog and team plan; drafting and reviewing code, scripts, tests and documentation |
| How the output was verified | Every code change was run: 55 automated API tests against PostgreSQL and an S3 emulator, an end-to-end script against the real deployment (29/29 checks), and all eight tests T1–T8 executed on AWS by the team with the evidence in this repository. Every AWS command was run by a team member in the Learner Lab, and every document was reviewed against the deployed system. |
| Responsibility | The team reviewed, ran and is accountable for all submitted work and can explain every part of it in the oral defence. |
