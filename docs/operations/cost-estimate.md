# Cost estimate

**Owner:** Mostafa Mohamed Ahmed · **Issue:** CORE-05 · **Requirement:** R8

Billing and Cost Explorer are blocked in the Learner Lab, so the table is built from the AWS Pricing Calculator and public price pages, and actual spend is tracked from the credit shown in the lab dashboard.

## Milestone A baseline

Unit prices checked **5 December 2026** against the AWS Price List for **us-east-1**. Assumes about 80 instance-hours per month, storage billed all month, and downloads within the free 100 GB per month of data transfer out. Lab budget: $50.

| Item | Assumption | $/month |
|---|---|---|
| EC2 t3.small | $0.0208/h × 80 h | 1.66 |
| Public IPv4 | $0.005/h × 80 h | 0.40 |
| EBS gp3 | (16 GiB root + 10 GiB data) × $0.08 | 2.08 |
| EBS snapshots | ~1 GiB × $0.05 | 0.05 |
| S3 Standard | 1 GB + 5k PUT/LIST + 15k GET | 0.05 |
| NAT Gateway, Elastic IP, load balancer | Not used; the S3 gateway endpoint is free | 0.00 |
| **Total** | | **≈ 4.24** |

## Final estimate · to update in CORE-05

| Item | Measured or assumed usage | Unit price (date checked) | $/month | Measured or estimated |
|---|---|---|---|---|
| EC2 runtime | | | | |
| Public IPv4 | | | | |
| EBS root and data volumes | | | | |
| EBS snapshots | | | | |
| S3 storage, including noncurrent versions | | | | |
| S3 requests | | | | |
| Data transfer out | | | | |
| **Total** | | | | |

## Hidden charges to watch

| Charge | How it appears | Prevention |
|---|---|---|
| Public IPv4 | Billed per hour while the instance holds an address | Stop the instance when not in use |
| Idle Elastic IP | Billed when not attached to a running instance | Do not allocate without approval; release in cleanup |
| Forgotten snapshots and restore-test volumes | Billed per GiB-month | Delete after the T5 test; cleanup checklist |
| Noncurrent S3 versions | Every overwrite keeps the old bytes | Lifecycle rule for noncurrent versions |
| NAT Gateway | Hourly plus per-GB charge | Not part of this design |

## Credit log

| Date | Credit remaining | Note |
|---|---|---|
| | | |
