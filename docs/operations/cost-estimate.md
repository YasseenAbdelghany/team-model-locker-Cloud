# Cost estimate

**Requirement:** R8 · **Issue:** CORE-05 (#13)

Billing and Cost Explorer are not reliable in the Learner Lab (budget data refreshes only every 8–12 hours), so the table uses AWS list prices for **us-east-1**, checked on **5 December 2026** (AWS Price List / Pricing Calculator), and actual spend is tracked from the credit shown in the lab.

## Deployed resources (measured on 2026-12-17)

| Resource | Size | Source |
|---|---|---|
| EC2 `tml-app` | t3.small, on-demand | [ec2.md](../infrastructure/ec2.md) |
| Public IPv4 | 1 auto-assigned address, released when the instance stops | — |
| EBS root `tml-root` | 16 GiB gp3 | [status](../evidence/T7/2026-12-17_iam-denied-status-reconcile_yasseen.png) |
| EBS data `tml-data` | 10 GiB gp3 | same |
| EBS snapshot | 1 × `tml-data` (incremental; ~50 MB of data used) | [T5](../evidence/T5/2026-12-17_snapshot-restore-verified_yasseen.png) |
| S3 `tml-artifacts-607799084840` | 5 object versions, a few KB | [status](../evidence/T7/2026-12-17_iam-denied-status-reconcile_yasseen.png) |
| S3 gateway endpoint | 1 | free |
| NAT Gateway, Elastic IP, load balancer | none | — |

## Monthly estimate

Assumption: **80 instance-hours per month** (about 20 four-hour lab sessions); storage is billed all month whether the instance runs or not.

| Item | Calculation | $/month | Type |
|---|---|---|---|
| EC2 t3.small | $0.0208/h × 80 h | 1.66 | estimated (hours) |
| Public IPv4 | $0.005/h × 80 h (only while running) | 0.40 | estimated |
| EBS gp3 | (16 + 10) GiB × $0.08 | 2.08 | measured size |
| EBS snapshot | incremental, < 1 GiB stored × $0.05 | 0.05 | estimated |
| S3 Standard | < 1 GB stored + a few thousand requests | 0.05 | estimated |
| Data transfer out | < 1 GB, inside the free 100 GB/month | 0.00 | estimated |
| S3 gateway endpoint | free | 0.00 | — |
| **Total** | | **≈ 4.24** | |

That is under 9 % of the $50 lab budget per month. The largest line is EBS, which is charged even while the instance is stopped.

## Hidden charges and how we avoid them

| Charge | How it appears | Our control |
|---|---|---|
| Public IPv4 | Per hour while an address is assigned | Stop the instance when not working; no Elastic IP |
| Idle Elastic IP | Per hour when not attached to a running instance | Not used |
| Forgotten volumes and snapshots | Per GiB-month | The restore-test volume is deleted by the test script; one snapshot kept; [cleanup checklist](cleanup-checklist.md) |
| Old S3 versions | Every overwrite keeps the old bytes | Lifecycle rule expires noncurrent versions after 30 days |
| Incomplete multipart uploads | Hidden storage | Lifecycle rule aborts them after 1 day |
| NAT Gateway | ~$0.045/h + per GB | Not part of the design (S3 gateway endpoint instead) |
| Instances restarted by the lab | Each new session starts stopped instances again | Stop `tml-app` at the start of a session if it is not needed |

## Credit log

| Date | Credit used | Note |
|---|---|---|
| 2026-12-17 | $0 of $50 | Shown in the lab after building the VPC, EC2, EBS and S3 (the figure lags 8–12 h) |
