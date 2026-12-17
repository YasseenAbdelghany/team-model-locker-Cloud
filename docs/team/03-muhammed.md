# Muhammed Adel Abdulrahman · Identity and storage

| | |
|---|---|
| **GitHub** | [@MuhammedAdel68](https://github.com/MuhammedAdel68) (accept the repo invitation first) |
| **You own** | LabRole and the IAM matrix, the S3 bucket, the EBS data volume, snapshot recovery, and the app's auth and S3 code |
| **Rubric you carry** | EBS/S3, persistence, backup and recovery (**4 marks**) + the IAM part of EC2/VPC/IAM |
| **Brief requirements** | **R3** IAM, **R4** EBS, **R5** S3 · tests **T3, T4, T5**, IAM part of **T6** |
| **Your issues** | [#5 B-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/5) · [#11 CORE-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11) · [#15 APP-00](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/15) · [#17 APP-01a](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/17) · bonus [#26](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/26) |

## Your mission

You make the data **safe and durable**. Files go to a private, versioned, encrypted S3 bucket; the database lives on its own EBS volume that survives container recreation and instance restarts; and you prove a snapshot can be restored. In the app you write two modules others call: `auth.py` (who is calling, and are they a lead) and `storage.py` (presigned upload and download, verification, restore).

## Dependencies

| You need | From | When |
|---|---|---|
| Version ID agreement (15 min) | Ahmed | Kickoff |
| EC2 instance ID and SSH access | Yasseen | End of Block A |
| Schema with `users` and `artifact_versions` on `main` | Ahmed | Middle of Block A |
| `PG_DATA_DIR` bind mount in `compose.yaml` | Arsany | Block B |

| Others need from you | Who | When |
|---|---|---|
| Bucket name `tml-artifacts-<account-id>` | Arsany (`.env`), Mostafa (scripts) | End of Block A |
| `/data/postgres` mounted on EC2 | Arsany | End of Block A |
| `auth.py` with `get_current_user` and `require_role` | Mostafa, Arsany, Ahmed | **Middle of Block B** (critical) |
| `storage.py` function signatures, then the code | Arsany | Signatures at kickoff, code in Block B |
| T3, T4, T5, IAM evidence | Soha | Day 2 |

## How you work in Yasseen's AWS account

SSH into the EC2 instance with your own key. On the instance, `aws` commands use the **LabRole instance profile** automatically, so you do not need anyone's credentials. If LabRole denies an action, Yasseen runs that one command in his console session while you watch. Rehearse everything in **your own Learner Lab** first.

## Day 1

### Kickoff
- [ ] Agree with Ahmed: API uses the UUID `artifact_versions.id`; humans see `v1, v2…`; S3 key `artifacts/<kind>/<artifact_id>/<filename>` (same key for every version); `s3_version_id` is stored on commit.
- [ ] Post the `storage.py` signatures for Arsany (see Block B).

### Block A: S3, LabRole, EBS ([#5](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/5), [#11](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11))

**S3 bucket.** Save these commands as `infra/storage/s3-setup.sh`:
```bash
#!/usr/bin/env bash
# Private, versioned, encrypted artifact bucket for Team Model Locker.
set -euo pipefail
REGION=us-east-1
BUCKET=tml-artifacts-$(aws sts get-caller-identity --query Account --output text)
aws s3api create-bucket --bucket "$BUCKET" --region $REGION          # no LocationConstraint in us-east-1
aws s3api put-bucket-versioning --bucket "$BUCKET" --versioning-configuration Status=Enabled
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-encryption --bucket "$BUCKET" --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-bucket-tagging --bucket "$BUCKET" --tagging \
  'TagSet=[{Key=Project,Value=team-model-locker},{Key=Owner,Value=Muhammed}]'
echo "$BUCKET"
```
- [ ] Post the bucket name in the team chat.

**Versioning proof (T4).**
```bash
printf 'id,text,label\n1,good,1\n' > reviews.csv && aws s3 cp reviews.csv s3://$BUCKET/tests/versioning-demo/reviews.csv
printf 'id,text,label\n1,good,1\n2,bad,0\n' > reviews.csv && aws s3 cp reviews.csv s3://$BUCKET/tests/versioning-demo/reviews.csv
aws s3api list-object-versions --bucket $BUCKET --prefix tests/versioning-demo/ \
  --query 'Versions[].{id:VersionId,latest:IsLatest,size:Size}' --output table
aws s3api get-object --bucket $BUCKET --key tests/versioning-demo/reviews.csv --version-id <OLD_ID> old.csv
curl -s -o /dev/null -w '%{http_code}\n' https://$BUCKET.s3.amazonaws.com/tests/versioning-demo/reviews.csv   # expect 403
```

**LabRole tests (IAM part of T6).** On the EC2 instance:
```bash
aws configure list                       # shows the iam-role source: no keys on disk
aws sts get-caller-identity              # allowed
aws s3api list-object-versions --bucket $BUCKET --max-items 5   # allowed
aws iam create-user --user-name tml-denied-test                 # expect AccessDenied
```
Fill [iam-matrix.md](../infrastructure/iam-matrix.md) with the results.

**EBS data volume (R4).** Save as `infra/storage/ebs-mount.sh`:
```bash
# From the instance (LabRole) or Yasseen's session:
IID=<instance-id>
VOL=$(aws ec2 create-volume --availability-zone us-east-1a --size 10 --volume-type gp3 \
  --tag-specifications 'ResourceType=volume,Tags=[{Key=Name,Value=tml-data},{Key=Project,Value=team-model-locker}]' \
  --query VolumeId --output text)
aws ec2 wait volume-available --volume-ids $VOL
aws ec2 attach-volume --volume-id $VOL --instance-id $IID --device /dev/sdf

# On the instance: t3 shows it as an NVMe device
lsblk                                    # find the 10G disk, e.g. nvme1n1
sudo file -s /dev/nvme1n1                # must say "data" (empty) before formatting!
sudo mkfs -t xfs /dev/nvme1n1
sudo mkdir -p /data && sudo mount /dev/nvme1n1 /data
echo "UUID=$(sudo blkid -s UUID -o value /dev/nvme1n1) /data xfs defaults,nofail 0 2" | sudo tee -a /etc/fstab
sudo mkdir -p /data/postgres
df -h /data
```
- [ ] Tell Arsany: "`/data/postgres` is ready, set `PG_DATA_DIR=/data/postgres` in the EC2 `.env`."

### Block B: the app modules

**`app/src/locker/auth.py`** ([#15](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/15)), needed by Mostafa and Arsany:
- [ ] `get_current_user`: read `Authorization: Bearer <token>`, SHA-256 it, look up `users.token_hash`; missing or unknown → `401` with `WWW-Authenticate: Bearer`.
- [ ] `require_role("lead")`: a member gets `403`.
- [ ] `GET /me` → `{"username": …, "role": …}`.
- [ ] Seed `lead-demo` and `member-demo` from `SEED_LEAD_TOKEN` / `SEED_MEMBER_TOKEN` (env), stored **hashed**. A small Python startup step is easier than SQL here.
- [ ] Tests: no token 401, wrong token 401, member on lead route 403, `/health` stays public.
- [ ] Merge, then post "auth is on main".

**`app/src/locker/services/storage.py`** ([#17](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/17)), needed by Arsany:

| Function | Does |
|---|---|
| `object_key(kind, artifact_id, filename) -> str` | `artifacts/<kind>/<artifact_id>/<filename>` |
| `presign_upload(key, sha256_hex, expires=900) -> str` | Presigned `put_object` |
| `verify_version(key, version_id, size, sha256_hex) -> (ok, reason)` | HEAD that exact version; compare size and checksum |
| `presign_download(key, version_id, filename, expires=900) -> str` | Presigned `get_object` with `VersionId` |
| `restore_version(key, version_id) -> str` | `copy_object` from that version; returns the new VersionId |

- [ ] boto3 client: `boto3.client("s3", region_name=os.environ["AWS_REGION"], config=Config(signature_version="s3v4"))`. No keys: the instance profile is used automatically.
- [ ] Checksum: simplest reliable option for small MVP files is to stream the object in `verify_version` and compute SHA-256. Document which option you used.
- [ ] Tests with `moto` (`from moto import mock_aws`) so they run without AWS.

## Day 2: the AWS session

- [ ] **T3 persistence:** create a run, note its ID; `docker compose up -d --force-recreate`; `GET` it again. Then Yasseen stops and starts the instance; `GET` it again. Save all outputs to `docs/evidence/T3/`.
- [ ] **T4:** the versioning proof above, plus the same through the app (upload twice, download v1 by presigned link). Evidence to `T4/`.
- [ ] **T5 snapshot and restore:**
  ```bash
  echo "restore-check $(date -u)" | sudo tee /data/RESTORE_CHECK.txt
  cd /opt/team-model-locker && docker compose stop db
  SNAP=$(aws ec2 create-snapshot --volume-id $VOL --description "tml-data T5" \
    --tag-specifications 'ResourceType=snapshot,Tags=[{Key=Project,Value=team-model-locker}]' \
    --query SnapshotId --output text)
  aws ec2 wait snapshot-completed --snapshot-ids $SNAP
  docker compose start db
  NEW=$(aws ec2 create-volume --snapshot-id $SNAP --availability-zone us-east-1a --volume-type gp3 \
    --tag-specifications 'ResourceType=volume,Tags=[{Key=Name,Value=tml-restore-test},{Key=Project,Value=team-model-locker}]' \
    --query VolumeId --output text)
  aws ec2 wait volume-available --volume-ids $NEW
  aws ec2 attach-volume --volume-id $NEW --instance-id $IID --device /dev/sdg
  lsblk                                                       # new disk, e.g. nvme2n1
  sudo mkdir -p /mnt/restore && sudo mount -o ro,nouuid /dev/nvme2n1 /mnt/restore
  cat /mnt/restore/RESTORE_CHECK.txt                          # the known file is there
  sudo ls /mnt/restore/postgres | head                        # database files are there
  ```
  Then unmount, detach and delete `tml-restore-test` (Mostafa logs it as the cleanup test). If any step is denied, screenshot the error and tell Yasseen right away.
- [ ] Write `docs/infrastructure/storage.md` and report §3 (IAM, EBS, S3): container layer vs Docker volume vs EBS bind mount, and why S3 for files.

## Done when

- [ ] Bucket: versioning on, all four public-access blocks, SSE-S3; two versions of one object retrieved through controlled access; anonymous access `403`.
- [ ] IAM matrix complete; allowed and denied action captured from the instance.
- [ ] PostgreSQL data on `/data/postgres` (EBS); the same record survives recreation and stop/start.
- [ ] Snapshot restored to a **new** volume and verified.
- [ ] `auth.py` and `storage.py` merged with tests.
- [ ] Issues #5, #11, #15, #17 closed; contribution-log rows added.

## Your part in the demo

Parts 3 and 4: **IAM and storage**. LabRole allowed vs denied, the S3 version list with a presigned download of the old version, and the restored snapshot.

## Questions you must be able to answer

- Why is an instance role safer than access keys in a `.env` file?
- What is the difference between the container's own storage, a Docker volume and the EBS bind mount?
- Why `-o nouuid` when mounting the restored volume?
- Why does S3 versioning protect against the "`best.ckpt` was overwritten" problem?
- What happens to a presigned URL when the lab credentials expire?
