#!/usr/bin/env bash
# host-check.sh: proves the EC2 host is bootstrapped and locked down (issues #4 B-02, #10 CORE-02).
#
# Shows   OS version, Docker / Compose / buildx versions, Docker enabled at boot, that IMDSv1 is
#         rejected (IMDSv2 only), the LabRole identity with no keys on disk, and listening sockets.
# Run on  the instance:  bash infra/ec2/host-check.sh | tee ~/host-check.txt
# Read-only. Access key values are masked.
set -uo pipefail
export AWS_DEFAULT_REGION=us-east-1
IMDS=http://169.254.169.254

run() { echo; echo "\$ $1"; bash -c "$1" 2>&1; }

echo "# Team Model Locker · EC2 host check · $(date -u '+%Y-%m-%d %H:%M:%S UTC') · $(hostname)"

echo; echo "## Operating system and container tooling"
run "grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release"
run "docker --version && docker compose version && docker buildx version"
run "systemctl is-enabled docker && systemctl is-active docker"
run "id ec2-user"

echo; echo "## IMDSv2 enforced: a request without a session token is rejected"
run "curl -s -o /dev/null -w 'IMDS without token -> HTTP %{http_code}\n' $IMDS/latest/meta-data/instance-id"
run "T=\$(curl -s -X PUT $IMDS/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60') && curl -s -o /dev/null -w 'IMDS with token    -> HTTP %{http_code}\n' -H \"X-aws-ec2-metadata-token: \$T\" $IMDS/latest/meta-data/instance-id"

echo; echo "## Instance role: credentials come from LabInstanceProfile, nothing stored on disk"
run "aws sts get-caller-identity --query Arn --output text"
run "aws configure list | grep -E 'access_key|secret_key' | sed -E 's/[*]+[A-Za-z0-9]{4}/****masked/'"
run "ls -la ~/.aws 2>/dev/null || echo 'no ~/.aws directory: no stored credentials'"

echo; echo "## Listening TCP sockets (only sshd until the Compose stack runs)"
run "sudo ss -tlnp"
