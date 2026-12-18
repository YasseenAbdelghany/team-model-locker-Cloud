# 7 · Cost, reflection and conclusion

## 7.1 Cost

With list prices for us-east-1 (checked 5 December 2026) and about 80 instance-hours a month, the deployment costs **≈ $4.24 per month**: t3.small $1.66, public IPv4 $0.40, 26 GiB of gp3 $2.08, the snapshot and S3 a few cents each, and no data-transfer charge inside the free 100 GB. EBS is the largest line and the only one billed while the instance is stopped. No NAT Gateway, Elastic IP or load balancer was created; the S3 gateway endpoint is free. The lab showed **$0 of $50** used after the build (its figure lags 8–12 hours). Full table and hidden charges: [cost-estimate.md](../operations/cost-estimate.md).

## 7.2 Cleanup

The [cleanup checklist](../operations/cleanup-checklist.md) removes resources in dependency order: instance, data volume, snapshots, every S3 version and delete marker, bucket, endpoint, security group, Internet Gateway, subnets, route tables, VPC; then a tag query must return nothing. The temporary restore volume of T5 is already deleted automatically by the test script.

## 7.3 Lessons learned

1. **Script first, click second.** Building every resource from a commented script made the environment reproducible after lab resets and turned the scripts into the documentation and the evidence.
2. **Verify the identity before running anything.** The Learner Lab's built-in terminal answers as a different AWS account; `aws sts get-caller-identity` caught it before any resource was created in the wrong place.
3. **Design for a changing IP.** Pointing Caddy at `<ip>.sslip.io` before every start gave a valid certificate in each session without a registered domain or a paid Elastic IP.
4. **Test locally against the same contract.** Running the end-to-end script against the API with a local PostgreSQL and an S3 emulator before the AWS session meant the first run on AWS passed 29/29.
5. **Make integrity visible.** Pending → committed states, exact S3 version IDs and a reconciliation report turned "which checkpoint produced F1 = 0.91?" into a query with one answer.

## 7.4 Future work

- A registered domain and an Elastic IP for a stable URL; CloudWatch alarms on the health endpoint.
- Database on its own instance in the private subnet (the bonus layout), reachable only from the application security group.
- Scheduled EBS snapshots (Data Lifecycle Manager) and S3 checksums on upload for large files.
- Continuous integration running the 60 tests and the image build on every pull request.
- For the bonus: a stable DuckDNS or registered name so the Claude and Codex connectors survive lab restarts, and read-only demo tokens.

## 7.5 Conclusion

Team Model Locker gives a student ML team one place where every dataset and checkpoint version is kept, every score points to the exact files that produced it, and the handed-in model is pinned by a lead. It runs as a three-container stack on a single EC2 instance inside a custom VPC, with the database isolated on an internal network and stored on a snapshotted EBS volume, artifacts in a private versioned S3 bucket, and access through an instance role instead of keys. All eight required tests pass on the deployment, with evidence in the repository. The optional bonus extends the same stack with a token-protected MCP server at `/mcp` and an agent that discovers its tools at runtime; both were verified on AWS against the public HTTPS endpoint, and the same server answered from the in-app agent, Claude and Codex (section 6).
