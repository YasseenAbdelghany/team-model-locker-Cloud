# Cleanup checklist

**Requirement:** R8 · **Issue:** CORE-05 (#13)

Run the **final teardown only after grading** (or when the teaching team says so). All commands run in **CloudShell** in `us-east-1`, from the repository folder, with the IDs saved in `~/tml-ids.env`.

## Find everything the project created

```bash
aws resourcegroupstaggingapi get-resources --tag-filters Key=Project,Values=team-model-locker \
  --query 'ResourceTagMappingList[].ResourceARN' --output table
```

## During the project

| Done | Resource | When | Command | Tested |
|:-:|---|---|---|---|
| ☑ | Restore-test EBS volume | Right after T5 | deleted automatically by `infra/storage/snapshot-restore-test.sh` (`detach-volume`, `wait volume-available`, `delete-volume`) | ✅ 2026-12-17: `vol-0196541440351b93e` deleted ([T5](../evidence/T5/2026-12-17_snapshot-restore-verified_yasseen.png)) |
| ☐ | Instance | End of every session | `aws ec2 stop-instances --instance-ids $INSTANCE_ID` or Console → Stop | ✅ used for the stop/start test on 2026-12-18 |

## Final teardown, in this order

```bash
source ~/tml-ids.env
```

| Done | Step | Command | Expected |
|:-:|---|---|---|
| ☐ | 1. Push the final evidence to Git | `git push` | evidence on GitHub |
| ☐ | 2. Terminate the instance (root volume is deleted with it) | `aws ec2 terminate-instances --instance-ids $INSTANCE_ID && aws ec2 wait instance-terminated --instance-ids $INSTANCE_ID` | `terminated` |
| ☐ | 3. Delete the data volume | `aws ec2 delete-volume --volume-id $DATA_VOLUME` | volume gone |
| ☐ | 4. Delete the project snapshots | `for s in $(aws ec2 describe-snapshots --owner-ids self --filters Name=tag:Project,Values=team-model-locker --query 'Snapshots[].SnapshotId' --output text); do aws ec2 delete-snapshot --snapshot-id $s; done` | none left |
| ☐ | 5. Empty the bucket, **all versions and delete markers** | `python3 -c "import boto3; boto3.resource('s3').Bucket('$S3_BUCKET').object_versions.delete()"` | 0 versions |
| ☐ | 6. Delete the bucket | `aws s3api delete-bucket --bucket $S3_BUCKET` | bucket gone |
| ☐ | 7. Delete the S3 gateway endpoint | `aws ec2 delete-vpc-endpoints --vpc-endpoint-ids $S3_ENDPOINT` | endpoint gone |
| ☐ | 8. Delete the security group | `aws ec2 delete-security-group --group-id $SG` | SG gone |
| ☐ | 9. Detach and delete the Internet Gateway | `aws ec2 detach-internet-gateway --internet-gateway-id $IGW --vpc-id $VPC && aws ec2 delete-internet-gateway --internet-gateway-id $IGW` | IGW gone |
| ☐ | 10. Delete the subnets | `aws ec2 delete-subnet --subnet-id $PUB_SUBNET && aws ec2 delete-subnet --subnet-id $PRIV_SUBNET` | subnets gone |
| ☐ | 11. Delete the custom route tables | `aws ec2 delete-route-table --route-table-id $PUB_RT && aws ec2 delete-route-table --route-table-id $PRIV_RT` | gone |
| ☐ | 12. Delete the VPC (also removes its main route table) | `aws ec2 delete-vpc --vpc-id $VPC` | VPC gone |
| ☐ | 13. Check nothing is left | the tag query above | empty list |
| ☐ | 14. Check the lab credit a day later | Lab page | no further usage |

There is no Elastic IP, NAT Gateway, load balancer or registered domain to remove: none were created.
