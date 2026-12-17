# T1 · Reachability: one run traced end to end on EC2

Owners: Yasseen (endpoint), Ahmed (workflow and trace), Arsany (stack). Needs the **AWS Learner Lab session**: the EC2 stack is running and the bucket is versioned.

## Steps (about 10 minutes)

1. On your laptop, with the public DNS name of `tml-app` and a member token from the EC2 `.env` (never commit it):
   ```bash
   export TML_URL=https://<ec2-public-dns>
   export TML_TOKEN=<SEED_MEMBER_TOKEN from /opt/team-model-locker/.env>
   python docs/evidence/T1/t1_workflow.py | tee docs/evidence/T1/$(date +%F)_workflow_ahmed.txt
   ```
   It checks `/health`, uploads one synthetic dataset and one synthetic checkpoint through presigned PUT URLs, commits both exact S3 versions, records a run with `f1 = 0.91`, and reads it back. It ends with `RUN_ID=<uuid>`.
2. On the EC2 host (SSH from the team /32), trace that run to the exact S3 versions. Copy the evidence file back to your laptop's repo afterwards (for example with `scp`):
   ```bash
   cd /opt/team-model-locker && set -a && . ./.env && set +a
   docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -x -v run_id="'<RUN_ID>'" -v release_id=NULL \
     < db/queries/trace.sql | tee docs/evidence/T1/$(date +%F)_trace_ahmed.txt
   ```
3. Prove that the S3 version IDs in the trace really exist (LabRole on EC2, or Learner Lab credentials on the laptop):
   ```bash
   aws s3api list-object-versions --bucket <S3_BUCKET> --prefix <dataset_s3_key from the trace> \
     --query 'Versions[].{VersionId:VersionId,Size:Size,LastModified:LastModified}' --output table \
     | tee -a docs/evidence/T1/$(date +%F)_trace_ahmed.txt
   ```
4. Check the files before committing: no tokens, and no presigned query strings (the script already removes them).
5. Fill the T1 row in [test-matrix.md](../../testing/test-matrix.md) and add a row to the contribution log.

## Expected result

- Every HTTP status is 200 or 201, and both commits return `"status": "committed"`.
- The trace shows `f1 = 0.91`, and its `dataset_s3_version_id` and `checkpoint_s3_version_id` are the same `x-amz-version-id` values the PUTs returned.
- `list-object-versions` lists those same version IDs.

## Rehearsal already done

[2026-12-17_local-rehearsal_ahmed.txt](2026-12-17_local-rehearsal_ahmed.txt) runs the same script and the same trace against the API from `main`, with S3 simulated by moto. It is **not** T1 evidence: it only shows that the script and the trace query work.
