# Mostafa Mohamed Ahmed · Automation and cost

| | |
|---|---|
| **GitHub** | [@mstfaBarakat](https://github.com/mstfaBarakat) (accept the repo invitation first) |
| **You own** | AWS CLI scripts, monitoring, the failure drill, the cost estimate, the cleanup checklist, and the leaderboard and release API |
| **Rubric you carry** | AWS CLI, observability, reliability and cost awareness (**2 marks**) + Workflow 2's ranking and promotion |
| **Brief requirements** | **R7** AWS CLI, **R8** operations and cost · tests **T7, T8** |
| **Your issues** | [#7 B-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/7) · [#13 CORE-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/13) · [#21 APP-02b](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/21) · bonus [#25](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/25) |

## Your mission

You make the system **operable**: anyone can check its health with one command, the team can break it on purpose and recover, the S3 files and the database can be checked against each other, and the cost and cleanup are known and tested. In the app you build the feature the users care about most: **"best F1 on dataset v3"** and the lead-only **promote to release**.

## Dependencies

| You need | From | When |
|---|---|---|
| Instance ID / `Project` tag, SSH access | Yasseen | End of Block A |
| Bucket name | Muhammed | End of Block A |
| Runs schema on `main` | Ahmed | Middle of Block A |
| `require_role("lead")` in `auth.py` | Muhammed | Block B (stub it until then) |
| Deployed stack for the failure drill | Arsany | Day 2 AWS session |
| Committed artifact records for the reconcile check | Arsany (APP-01b) | Day 2 |

| Others need from you | Who | When |
|---|---|---|
| `scripts/status.sh` | Everyone (session start), Soha (T7) | End of Block A |
| Risk register (Milestone B requirement) | Soha | End of Day 1 |
| Leaderboard + releases on `main` | Soha (tests), Ahmed (trace) | End of Day 1 |
| Cost table + tested cleanup | Soha (report §6) | Day 2 |

## How you work in Yasseen's AWS account

Rehearse your scripts in **your own** Learner Lab today. On Day 2, SSH into the EC2 instance with your own key and run them there: the instance's LabRole profile gives the AWS CLI its permissions, so no one shares credentials.

## Day 1

### Kickoff
- [ ] Accept the repository invitation and set `git config user.email` to the email on your GitHub account.

### Block A: status script + risk register ([#7](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/7))

**`scripts/status.sh`.** Structure it like this:
```bash
#!/usr/bin/env bash
# status.sh: one-command health check of the Team Model Locker AWS resources.
# Inputs:   --region (default us-east-1)  --tag (default Project=team-model-locker)  --bucket NAME (optional)
# Example:  ./scripts/status.sh --bucket tml-artifacts-123456789012
# Output:   instance state, IP, status checks, attached volumes, bucket versioning
# Exit:     0 healthy · 1 usage/credentials error · 2 resource missing or unhealthy
set -euo pipefail
# 1. parse flags, print usage on -h
# 2. preflight: command -v aws; aws sts get-caller-identity (exit 1 with a clear message if it fails)
# 3. EC2: describe-instances by tag → id, state, type, AZ, public IP; describe-instance-status --include-all-instances
# 4. EBS: describe-volumes --filters Name=attachment.instance-id,Values=$IID
# 5. S3 (if --bucket): get-bucket-versioning; count list-object-versions under artifacts/
# 6. exit 2 if instance missing, not running, or a status check is not "ok"
```
Useful queries:
```bash
aws ec2 describe-instances --filters "Name=tag:Project,Values=team-model-locker" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
  --query 'Reservations[].Instances[].[InstanceId,State.Name,InstanceType,Placement.AvailabilityZone,PublicIpAddress]' --output text
aws ec2 describe-instance-status --instance-ids "$IID" --include-all-instances \
  --query 'InstanceStatuses[].[SystemStatus.Status,InstanceStatus.Status]' --output text
aws ec2 describe-volumes --filters Name=attachment.instance-id,Values="$IID" \
  --query 'Volumes[].[VolumeId,Size,VolumeType,State,Attachments[0].Device]' --output table
```
- [ ] Test three cases and save them to `docs/evidence/T7/`: healthy (exit 0), expired credentials (exit 1), wrong tag (exit 2).

**`docs/operations/risk-register.md`.** Columns: ID · risk · likelihood · impact · owner · mitigation · status. At least these:

| Risk | Owner |
|---|---|
| New public IP after every lab restart | Yasseen |
| 4-hour sessions stop the instance mid-work | Yasseen |
| IAM users/roles cannot be created | Muhammed |
| Presigned URLs die when lab credentials expire | Muhammed |
| Lab credit runs out | Mostafa |
| DB init scripts run only on an empty data dir | Ahmed |
| Certificate rate limits if Caddy data is not persisted | Arsany |
| File in S3 without a database record (orphan) | Mostafa |
| CloudWatch or snapshot restore blocked by the lab | Mostafa / Muhammed |

### Block B: leaderboard and releases ([#21](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/21))
- [ ] `app/src/locker/routers/leaderboard.py`:
  - `GET /leaderboard?dataset_version_id=<uuid>&metric=f1&limit=10` → only runs on **that** dataset version
  - `POST /releases {run_id, note}` → `require_role("lead")`, copies the run's `checkpoint_version_id` into the release, `201`
  - `GET /releases` → newest first
- [ ] Rank in SQL:
  ```sql
  SELECT RANK() OVER (ORDER BY m.value DESC, r.created_at) AS rank,
         r.id, r.name, m.value, cv.version_number AS checkpoint_v, cv.s3_version_id
  FROM runs r
  JOIN run_metrics m       ON m.run_id = r.id AND m.metric_name = %(metric)s
  JOIN artifact_versions cv ON cv.id = r.checkpoint_version_id
  WHERE r.dataset_version_id = %(dataset_version_id)s
  ORDER BY rank
  LIMIT %(limit)s;
  ```
- [ ] Status codes: unknown dataset version `404`; member promoting `403`; unknown run `404`.
- [ ] Tests: a higher score on **another** dataset version never appears; member promotion is rejected and creates nothing.
- [ ] Merge, then post "leaderboard is on main" for Soha.

## Day 2: the AWS session

- [ ] **T7:** run at least three CLI operations across two services from the instance (EC2 status, EBS volumes and snapshots, S3 versions) and `status.sh`. Save outputs to `docs/evidence/T7/`.
- [ ] **`scripts/reconcile-s3-db.sh`** (report-only, never deletes):
  ```bash
  aws s3api list-object-versions --bucket "$BUCKET" --prefix artifacts/ \
    --query 'Versions[].[Key,VersionId]' --output text | sort > /tmp/s3.txt
  docker compose exec -T db psql -U locker -d locker -At -F $'\t' \
    -c "select s3_key, s3_version_id from artifact_versions where status='committed'" | sort > /tmp/db.txt
  echo "Orphans (in S3, no committed record):";   comm -23 /tmp/s3.txt /tmp/db.txt
  echo "Missing (committed record, not in S3):";  comm -13 /tmp/s3.txt /tmp/db.txt
  ```
  Prove it works: upload one file directly with `aws s3 cp` (bypassing the API) and show it reported as an orphan. Exit `2` when anything is found.
- [ ] **T8 failure drill** with Arsany and Soha: write down scenario, detection, diagnosis, recovery, recheck and the **measured recovery time** in the test matrix.
- [ ] Monitoring evidence. CloudWatch is on our Learner Lab's allowed list, so capture real metrics, plus console status checks, `docker stats --no-stream`, `docker compose ps` and logs:
  ```bash
  aws cloudwatch get-metric-statistics --namespace AWS/EC2 --metric-name CPUUtilization \
    --dimensions Name=InstanceId,Value=$IID --period 300 --statistics Average \
    --start-time $(date -u -d '-1 hour' +%FT%TZ) --end-time $(date -u +%FT%TZ) --output table
  ```
- [ ] **Cleanup test:** delete Muhammed's `tml-restore-test` volume and one test snapshot using your checklist commands; save the output. Complete [cleanup-checklist.md](../operations/cleanup-checklist.md).
- [ ] **Cost:** update [cost-estimate.md](../operations/cost-estimate.md) with the hours actually used, both EBS volumes, snapshots, S3 including old versions, and public IPv4; write down the lab credit before and after.
- [ ] Write report §6 (cost, cleanup, lessons learned) and one paragraph on a CLI **advantage** (repeatable, reviewable in Git) and **limitation** (less discoverable, output parsing) vs the console.

## Done when

- [ ] At least three CLI operations across at least two services, plus `status.sh` and `reconcile-s3-db.sh`, commented, with inputs, expected output and safe error handling.
- [ ] Failure drill recorded end to end with a measured recovery time.
- [ ] Cost table with region, date, assumptions; cleanup checklist tested on disposable resources.
- [ ] Leaderboard and lead-only releases merged with tests.
- [ ] Issues #7, #13, #21 closed; contribution-log rows added.

## Your part in the demo

Parts 2 and 5: the **leaderboard and promotion** in the live workflow, then `status.sh`, the failure-and-recovery result and the cost table.

## Questions you must be able to answer

- Give one advantage and one limitation of the AWS CLI compared with the console.
- What happens if a file reaches S3 but the database record is never committed? How do you find it?
- Which AWS charges could surprise us after the project, and how does the cleanup prevent them?
- How did you detect, diagnose and fix the failure, and how long did recovery take?
