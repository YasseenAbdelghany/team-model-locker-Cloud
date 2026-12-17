#!/usr/bin/env bash
# launch-instance.sh: launches the Team Model Locker EC2 host in the public subnet (issues #4, #10).
#
# Instance  tml-app · Amazon Linux 2023 x86_64 · t3.small · us-east-1a · IMDSv2 required
#           LabInstanceProfile (LabRole) · key pair vockey · 16 GiB gp3 root · bootstrapped by user-data.sh
# Input     IDS_FILE (default ~/tml-ids.env, written by create-network.sh), OWNER (default Yasseen)
# Run from  the repository root (it reads infra/ec2/user-data.sh), in CloudShell
# Output    instance ID and public IP; INSTANCE_ID is appended to IDS_FILE
# Exit      0 launched · 1 missing input or credentials · 3 tml-app already exists (nothing changed)
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1
IDS_FILE=${IDS_FILE:-$HOME/tml-ids.env}
OWNER=${OWNER:-Yasseen}
T="{Key=Project,Value=team-model-locker},{Key=Owner,Value=$OWNER}"

[ -f "$IDS_FILE" ] || { echo "$IDS_FILE not found. Run infra/network/create-network.sh first." >&2; exit 1; }
[ -f infra/ec2/user-data.sh ] || { echo "Run this from the repository root." >&2; exit 1; }
# shellcheck source=/dev/null
source "$IDS_FILE"

existing=$(aws ec2 describe-instances \
  --filters Name=tag:Name,Values=tml-app Name=instance-state-name,Values=pending,running,stopping,stopped \
  --query 'Reservations[0].Instances[0].InstanceId' --output text) || exit 1
[ "$existing" = "None" ] || { echo "tml-app already exists ($existing). Nothing was launched." >&2; exit 3; }

AMI=$(aws ssm get-parameter --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
        --query Parameter.Value --output text 2>/dev/null) \
  || AMI=$(aws ec2 describe-images --owners amazon \
        --filters 'Name=name,Values=al2023-ami-2023.*-kernel-*-x86_64' Name=state,Values=available \
        --query 'sort_by(Images,&CreationDate)[-1].ImageId' --output text)

IID=$(aws ec2 run-instances --image-id "$AMI" --instance-type t3.small --key-name vockey \
  --subnet-id "$PUB_SUBNET" --security-group-ids "$SG" \
  --iam-instance-profile Name=LabInstanceProfile \
  --metadata-options HttpTokens=required,HttpEndpoint=enabled \
  --block-device-mappings 'DeviceName=/dev/xvda,Ebs={VolumeSize=16,VolumeType=gp3,DeleteOnTermination=true}' \
  --user-data file://infra/ec2/user-data.sh \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=tml-app},$T]" \
                       "ResourceType=volume,Tags=[{Key=Name,Value=tml-root},$T]" \
  --query 'Instances[0].InstanceId' --output text)

echo "Launched $IID from $AMI. Waiting until it is running..."
aws ec2 wait instance-running --instance-ids "$IID"
IP=$(aws ec2 describe-instances --instance-ids "$IID" \
  --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)
echo "INSTANCE_ID=$IID" >> "$IDS_FILE"

echo
echo "tml-app $IID is running at $IP"
echo "Docker is installed by user data within ~3 minutes. Then:"
echo "  ssh -i ~/.ssh/labsuser.pem ec2-user@$IP 'docker compose version'   # from the Learner Lab terminal"
