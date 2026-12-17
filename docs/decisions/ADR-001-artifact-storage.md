# ADR-001 · Artifact bytes in S3, records in PostgreSQL on EBS

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-12-17 |
| **Author** | Ahmed Khaled Ahmed |
| **Reviewed by** | Muhammed (storage), Arsany (artifact API) · pending, comment on #9 |

## Decision question

Where should dataset and checkpoint **bytes** live, and where should the **records** about them (versions, runs, metrics, releases) live?

## Alternatives

| Option | Fair description |
|---|---|
| A · S3 for bytes, PostgreSQL on EBS for records | Versioned private bucket; the API stores each object's `VersionId` in `artifact_versions`. Clients upload and download directly with 15-minute presigned URLs. |
| B · Everything on the EBS volume | Files under `/data/artifacts/<name>/v<n>`, streamed through the API; history built by our own naming. |
| C · Bytes as `bytea` in PostgreSQL | One system: each version is a row holding the file. |

## Criteria

Exact version history, sharing one version safely, durability, capacity growth, cost on the lab budget, effort and failure modes.

## Evidence

| Criterion | A · S3 + EBS | B · EBS only | C · DB BLOBs | Type |
|---|---|---|---|---|
| Version history | Built in: every PUT to the same key gets a new `VersionId`; old ones stay retrievable | Hand-made naming; an overwrite is a bug away | Rows per version; works | source (1) |
| Sharing one exact version | Presigned GET with `versionId`, expires in 900 s, bucket stays private | Must stream through the API, which holds the connection for the whole download | Same as B, plus the bytes pass through the database | source (2), opinion |
| Durability | Designed for 99.999999999 % across AZs | One volume in one AZ; snapshots are manual | Same volume as B | source (3) |
| Capacity | No provisioning | Resize the volume; billed for provisioned size | Database and every snapshot grow with every checkpoint | source (4) |
| Cost of 20 GB of artifacts | ≈ $0.46/month (S3 Standard $0.023/GB) | ≈ $1.60/month (gp3 $0.08/GB provisioned) | ≥ B, plus larger snapshots | estimated, us-east-1 list prices |
| Records (runs, metrics, joins) | PostgreSQL: transactions, foreign keys, `ORDER BY value DESC` with an index | same | same | opinion |
| Traceability | `db/queries/trace.sql` returns the exact dataset and checkpoint `VersionId` of a run (test `test_trace_query_returns_exact_s3_versions`) | Paths only | Row ids only | **measured** (local, seeded data) |

## Sources

1. AWS, *Retaining multiple versions of objects with S3 Versioning*, https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html
2. AWS, *Sharing objects with presigned URLs*, https://docs.aws.amazon.com/AmazonS3/latest/userguide/ShareObjectPreSignedURL.html
3. AWS, *Data protection in Amazon S3*, https://docs.aws.amazon.com/AmazonS3/latest/userguide/DataDurability.html
4. AWS, *Amazon EBS volume types*, https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html

## Choice and justification

**A.** Each service does what it is built for: S3 gives exact, durable, shareable versions without us writing version logic, and the bytes never pass through the t3.small. PostgreSQL on the EBS volume holds the small relational records that need transactions and joins (leaderboard, release). The two are tied by storing `s3_version_id` on every committed version.

## Limitations

- Two stores can drift (an S3 version with no committed row, or the reverse); CORE-05 adds a reconciliation check.
- Presigned URLs are signed with the Learner Lab session credentials and stop working when the session ends, even inside the 15 minutes.
- If files were tiny and never shared, B would be simpler. Files over 5 GB would need multipart presigned uploads, which the MVP does not implement.
