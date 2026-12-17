# Evidence

> **All evidence in one document:** [Team-Model-Locker-Evidence.pdf](Team-Model-Locker-Evidence.pdf) (22 pages, 29 items grouped by project area, each introduced by what it shows and the requirement and test it proves). Rebuild with `python docs/evidence/build-evidence-pdf.py`.

Sanitized proof that each requirement works. Graders read this folder together with the [test matrix](../testing/test-matrix.md).

| Folder | Holds | Main contributors |
|---|---|---|
| `milestone-b/` | Checkpoint evidence: local demo output, EC2/VPC setup, LabRole and S3 checks, status script output | Everyone |
| `T1/` | Workflow completed through the EC2 endpoint | Yasseen, Ahmed, Arsany |
| `T2/` | `docker compose ps`, logs, health check output | Arsany |
| `T3/` | Same record before and after recreation and stop/start | Muhammed, Arsany |
| `T4/` | S3 version list, old version retrieval, denied anonymous access | Muhammed |
| `T5/` | Snapshot, restored volume, verified record or file | Muhammed |
| `T6/` | Allowed and blocked network paths, IAM allowed and denied | Yasseen, Muhammed |
| `T7/` | AWS CLI outputs and script runs | Mostafa |
| `T8/` | Failure, diagnosis, recovery, recheck | Arsany, Mostafa |

## Naming

`YYYY-MM-DD_<what>_<member>.<ext>`, for example `2026-12-20_blocked-5432_yasseen.txt`.

## Capture

- Prefer text: run the command with `| tee <file>` so the exact command and output are kept together. Put the command on the first line of the file if `tee` did not record it.
- Use screenshots for console-only views (Learner Lab credit, console status checks) and crop them to what matters.
- Keep evidence of failures and blocked lab actions too; they show diagnosis and honesty.

## Sanitize before committing

| Remove or mask | Why |
|---|---|
| Bearer tokens, passwords, `.env` contents | Secrets |
| `X-Amz-Signature`, `X-Amz-Credential`, `X-Amz-Security-Token` in presigned URLs | A live URL grants access until it expires |
| Temporary AWS credentials (`aws_access_key_id`, `aws_secret_access_key`, `aws_session_token`) | Secrets |
| Private keys and key fingerprints you do not need | Secrets |
| Personal data | Synthetic data only |

Public IP addresses, instance IDs and the AWS account ID are not secrets, but mask the account ID in screenshots if you prefer.
