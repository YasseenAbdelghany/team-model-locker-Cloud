# Cleanup checklist

**Owner:** Mostafa Mohamed Ahmed · **Issue:** CORE-05 · **Requirement:** R8

> Skeleton. Add the exact command and expected output for each step, then **test it on disposable resources** (for example the T5 restore volume and a test snapshot) and link the evidence. Run the full teardown only after the final grades, or when the teaching team says so.

Find everything the project created:

```bash
aws resourcegroupstaggingapi get-resources \
  --tag-filters Key=Project,Values=team-model-locker \
  --region us-east-1 --query 'ResourceTagMappingList[].ResourceARN'
```

## During the project

| Done | Resource | When | Command | Tested |
|:-:|---|---|---|---|
| ☐ | Restore-test EBS volume | Right after T5 is evidenced | *to fill* | ⬜ |
| ☐ | Extra snapshots beyond the one kept for evidence | After T5 | *to fill* | ⬜ |
| ☐ | Test S3 objects outside `artifacts/` | After each test | *to fill* | ⬜ |
| ☐ | Instance stopped | End of every session | *to fill* | ⬜ |

## Final teardown, in this order

| Done | Step | Command | Expected | Tested |
|:-:|---|---|---|---|
| ☐ | Export final evidence and push to Git | `git push` | Evidence on GitHub | — |
| ☐ | Stop the Compose stack | `docker compose down` | Containers removed | ⬜ |
| ☐ | Terminate the EC2 instance | *to fill* | `terminated` | ⬜ |
| ☐ | Delete the EBS data volume (after a final snapshot if needed) | *to fill* | Volume gone | ⬜ |
| ☐ | Delete snapshots | *to fill* | None left with the project tag | ⬜ |
| ☐ | Empty the bucket, **including all versions and delete markers**, then delete it | *to fill* | Bucket gone | ⬜ |
| ☐ | Delete the S3 gateway endpoint | *to fill* | Endpoint gone | ⬜ |
| ☐ | Delete the security group | *to fill* | SG gone | ⬜ |
| ☐ | Detach and delete the Internet Gateway | *to fill* | IGW gone | ⬜ |
| ☐ | Delete subnets and route tables | *to fill* | Gone | ⬜ |
| ☐ | Delete the VPC | *to fill* | Gone | ⬜ |
| ☐ | Release any Elastic IP (if one was approved) | *to fill* | None allocated | ⬜ |
| ☐ | Remove the DNS record | Provider console | Name no longer resolves | ⬜ |
| ☐ | Run the tag query above | — | Empty list | ⬜ |
