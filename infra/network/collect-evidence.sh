#!/usr/bin/env bash
# collect-evidence.sh: saves the network and EC2 configuration as text evidence (issues #4 B-02, #10 CORE-02).
#
# Read-only: it describes resources and changes nothing. Each command is printed above its output.
# Input    IDS_FILE (default ~/tml-ids.env, written by create-network.sh and launch-instance.sh)
# Output   OUT (default ~/b02-aws-evidence.txt). Team members' SSH /32 addresses are masked to a.b.x.x.
# Run in   CloudShell, then download the file with Actions → Download file
# Exit     0 written · 1 IDS_FILE missing or no credentials
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1
IDS_FILE=${IDS_FILE:-$HOME/tml-ids.env}
OUT=${OUT:-$HOME/b02-aws-evidence.txt}
[ -f "$IDS_FILE" ] || { echo "$IDS_FILE not found. Run create-network.sh first." >&2; exit 1; }
# shellcheck source=/dev/null
source "$IDS_FILE"
NAME='Tags[?Key==`Name`]|[0].Value'

run() { echo; echo "\$ $*"; "$@"; }

{
  echo "# Team Model Locker · network and EC2 configuration · $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
  run aws sts get-caller-identity --query Account --output text

  echo; echo "## VPC"
  run aws ec2 describe-vpcs --vpc-ids "$VPC" \
    --query "Vpcs[].{Name:$NAME,VpcId:VpcId,Cidr:CidrBlock,State:State}" --output table
  run aws ec2 describe-vpc-attribute --vpc-id "$VPC" --attribute enableDnsHostnames \
    --query EnableDnsHostnames.Value --output text

  echo; echo "## Subnets"
  run aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC" \
    --query "Subnets[].{Name:$NAME,SubnetId:SubnetId,Cidr:CidrBlock,AZ:AvailabilityZone,AutoPublicIp:MapPublicIpOnLaunch}" \
    --output table

  echo; echo "## Route tables (the private table must have no 0.0.0.0/0 route)"
  run aws ec2 describe-route-tables --filters "Name=vpc-id,Values=$VPC" \
    --query "RouteTables[].{Name:$NAME,Id:RouteTableId,Subnets:Associations[].SubnetId,Routes:Routes[].{Destination:DestinationCidrBlock,PrefixList:DestinationPrefixListId,Target:GatewayId}}" \
    --output json

  echo; echo "## Internet Gateway"
  run aws ec2 describe-internet-gateways --internet-gateway-ids "$IGW" \
    --query "InternetGateways[].{Name:$NAME,Id:InternetGatewayId,Vpc:Attachments[0].VpcId,State:Attachments[0].State}" \
    --output table

  echo; echo "## S3 gateway endpoint"
  run aws ec2 describe-vpc-endpoints --vpc-endpoint-ids "$S3_ENDPOINT" \
    --query "VpcEndpoints[].{Id:VpcEndpointId,Service:ServiceName,Type:VpcEndpointType,State:State,RouteTables:RouteTableIds}" \
    --output json

  echo; echo "## Security group inbound rules (no rule for 5432 or 8000)"
  run aws ec2 describe-security-groups --group-ids "$SG" \
    --query "SecurityGroups[].IpPermissions[].{Port:FromPort,Protocol:IpProtocol,Sources:IpRanges[].[CidrIp,Description]}" \
    --output json

  if [ -n "${INSTANCE_ID:-}" ]; then
    echo; echo "## EC2 instance (IMDSv2 = HttpTokens required, LabInstanceProfile attached)"
    run aws ec2 describe-instances --instance-ids "$INSTANCE_ID" \
      --query "Reservations[].Instances[].{Name:$NAME,Id:InstanceId,Type:InstanceType,AMI:ImageId,AZ:Placement.AvailabilityZone,Subnet:SubnetId,PrivateIp:PrivateIpAddress,PublicIp:PublicIpAddress,HttpTokens:MetadataOptions.HttpTokens,Profile:IamInstanceProfile.Arn,State:State.Name,SecurityGroups:SecurityGroups[].GroupName}" \
      --output json
    AMI=$(aws ec2 describe-instances --instance-ids "$INSTANCE_ID" --query 'Reservations[0].Instances[0].ImageId' --output text)
    run aws ec2 describe-images --image-ids "$AMI" --query 'Images[].{Id:ImageId,Name:Name,Created:CreationDate}' --output table
    run aws ec2 describe-volumes --filters "Name=attachment.instance-id,Values=$INSTANCE_ID" \
      --query "Volumes[].{Name:$NAME,Id:VolumeId,SizeGiB:Size,Type:VolumeType,Device:Attachments[0].Device}" --output table
    run aws ec2 describe-instance-status --instance-ids "$INSTANCE_ID" --include-all-instances \
      --query 'InstanceStatuses[].{State:InstanceState.Name,System:SystemStatus.Status,Instance:InstanceStatus.Status}' --output table
  fi
} 2>&1 | sed -E 's#([0-9]{1,3}\.[0-9]{1,3})\.[0-9]{1,3}\.[0-9]{1,3}/32#\1.x.x/32#g' | tee "$OUT"

echo
echo "Saved to $OUT. Download it with CloudShell → Actions → Download file."
