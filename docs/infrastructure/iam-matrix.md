# IAM permission matrix

**Requirement:** R3 · **Test:** T6 · **Issues:** B-03 (#5), CORE-03 (#11), APP-00 (#15)

The Learner Lab does not allow creating IAM users, roles or policies. The pre-provisioned **LabInstanceProfile** (role **LabRole**) is attached to the EC2 instance and this matrix is built on it, as the brief's pre-approved alternative describes.

## Principals

| Principal | How it authenticates | Used for |
|---|---|---|
| Team members (console, CloudShell) | Learner Lab federated session (`voclabs`), temporary credentials | Creating and inspecting resources (scripts in `infra/`) |
| EC2 workload (`api` container, scripts on the host) | LabInstanceProfile → LabRole, temporary credentials from **IMDSv2** | Presigning, verifying and copying S3 objects; status, snapshot and reconcile scripts |
| Application users | Bearer token → `users` row (`member` / `lead`), SHA-256 stored | API calls; `lead` only for `POST /releases` |
| Anonymous internet clients | Presigned URL for one object version, 15 minutes | Uploading and downloading one exact file |

## Matrix (tested 2026-12-17)

| Principal | Action | Resource | Needed for | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| EC2 workload | `sts:GetCallerIdentity` | — | Proving which role the instance uses | Allow | ✅ `assumed-role/LabRole/i-0823d6268542e125a` | [host check](../evidence/milestone-b/2026-12-17_host-check_yasseen.webp) |
| EC2 workload | `s3:PutObject` (signed into a presigned PUT) | `tml-artifacts-*/artifacts/*` | Workflow 1 upload | Allow | ✅ uploads committed | [e2e](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) |
| EC2 workload | `s3:GetObjectVersion`, `s3:GetObject` | `tml-artifacts-*/artifacts/*` | HEAD and hash of the exact version; presigned GET | Allow | ✅ verification and download | [e2e](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) |
| EC2 workload | `s3:PutObject` with a versioned copy source | `tml-artifacts-*/artifacts/*` | Restore an old version | Allow | ✅ v3 restored | [e2e](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) |
| EC2 workload | `s3:ListBucketVersions`, `s3:GetBucketVersioning`, `s3:GetEncryptionConfiguration`, `s3:GetBucketPublicAccessBlock` | `tml-artifacts-*` | Status and reconcile scripts | Allow | ✅ | [status](../evidence/T7/2026-12-17_iam-denied-status-reconcile_yasseen.png) |
| EC2 workload | `ec2:DescribeInstances`, `ec2:DescribeInstanceStatus`, `ec2:DescribeVolumes`, `ec2:DescribeSnapshots` | `*` | Status script | Allow | ✅ | [status](../evidence/T7/2026-12-17_iam-denied-status-reconcile_yasseen.png) |
| EC2 workload | `ec2:CreateSnapshot`, `ec2:CreateVolume`, `ec2:AttachVolume`, `ec2:DetachVolume`, `ec2:DeleteVolume` | data volume and its restore copy | Snapshot and restore test (T5) | Allow | ✅ | [T5](../evidence/T5/2026-12-17_snapshot-restore-verified_yasseen.png) |
| EC2 workload | `iam:CreateUser` | `*` | Nothing: denial test | **Deny** | ✅ `AccessDenied … no identity-based policy allows the iam:CreateUser action` | [T7/T6](../evidence/T7/2026-12-17_iam-denied-status-reconcile_yasseen.png) |
| Anonymous | `s3:GetObject` without a signature | any object | Nothing: Block Public Access test | **Deny** | ✅ HTTP 403 | [e2e](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) |
| Application member | `POST /releases` | API | Nothing: role test | **Deny** | ✅ HTTP 403, no release stored | [e2e](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) |
| Any caller without a token | any endpoint except `/health` | API | Nothing | **Deny** | ✅ HTTP 401 | [e2e](../evidence/T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png) |

## Why an instance role instead of access keys

- Credentials are **temporary** and rotated automatically; they reach the instance only through IMDSv2, which rejects token-less requests (`IMDS without token → HTTP 401`).
- Nothing is stored on disk or in `.env`: `aws configure list` shows the `iam-role` source and `~/.aws` holds only the CLI cache. There is nothing to leak through Git or a screenshot.
- Permissions belong to the workload, not to a person, and end the moment the profile is detached.

## Least privilege in this lab

LabRole is broader than this application needs, and the lab does not let us narrow it. We compensate in layers: the bucket stays private with all four Block Public Access settings; the API only hands out presigned URLs for **one exact object version** with a **15-minute** expiry; the database is unreachable from outside the host; and every application call is scoped by a bearer token with a role. The **Allow** rows above are the documented minimum a production policy would grant (S3 actions limited to `tml-artifacts-*/artifacts/*`, EC2 describe actions and snapshot actions on the tagged data volume only).
