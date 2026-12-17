# infra/ · AWS infrastructure as commands

Learner Lab sessions end and accounts can reset. Every console action we take must also exist here as a commented command sequence or script, so the environment can be rebuilt quickly and graders can see exactly what was configured. The explanations live in [docs/infrastructure](../docs/infrastructure/README.md).

| Folder | Content | Owner | Issues |
|---|---|---|---|
| `network/` | VPC, subnets, route tables, Internet Gateway, S3 gateway endpoint, security group (AWS CLI) | Yasseen | B-02, CORE-02 |
| `ec2/` | `user-data.sh` bootstrap (Docker, Compose plugin, Git), `model-locker.service` systemd unit, instance launch command | Yasseen, Arsany | B-02, CORE-02, CORE-04 |
| `storage/` | `s3-setup.sh` (versioning, Block Public Access, SSE-S3, lifecycle), `ebs-create-attach.sh`, `ebs-mount.sh` (format, mount at `/data`, fstab), `snapshot-restore-test.sh` (T5), `t3-persistence-check.sh` (T3 record check across recreate and stop/start) | Muhammed | B-03, CORE-03 |

## Rules

- Region `us-east-1`, AZ `us-east-1a`, names and tags from the [project plan conventions](../docs/project-plan.md#conventions).
- Scripts are idempotent where practical: check whether a resource exists before creating it.
- No account-specific secrets. Pass IDs as arguments or look them up by tag.
- Destructive commands (delete, terminate) belong in the cleanup checklist, not in setup scripts.
