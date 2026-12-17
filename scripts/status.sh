#!/usr/bin/env bash
# status.sh: one-command health check of the Team Model Locker AWS resources (issues #7 B-05, #13 CORE-05 · R7).
#
# Inputs   --region REGION      default us-east-1
#          --tag KEY=VALUE      default Project=team-model-locker (finds the instance and volumes)
#          --bucket NAME        optional; default tml-artifacts-<account-id> if it exists
#          -h | --help
# Example  bash scripts/status.sh
# Output   instance state, type, AZ, public IP and status checks; attached EBS volumes; S3 versioning,
#          encryption, public-access block and object-version count; latest snapshot of the data volume
# Exit     0 healthy · 1 usage or credentials problem · 2 a resource is missing or unhealthy
# Runs in  CloudShell, on the EC2 host (instance profile) or Git Bash with lab credentials. No credentials inside.
set -euo pipefail
REGION=us-east-1; TAG=Project=team-model-locker; BUCKET=""
usage() { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; }
while [ $# -gt 0 ]; do
  case $1 in
    --region) REGION=$2; shift 2 ;;
    --tag) TAG=$2; shift 2 ;;
    --bucket) BUCKET=$2; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 1 ;;
  esac
done
export AWS_DEFAULT_REGION=$REGION
KEY=${TAG%%=*}; VALUE=${TAG#*=}
STATUS=0
warn() { echo "  !! $*"; STATUS=2; }

command -v aws >/dev/null || { echo "aws CLI not found" >&2; exit 1; }
ACCOUNT=$(aws sts get-caller-identity --query Account --output text 2>/dev/null) \
  || { echo "AWS credentials missing or expired: start the lab and use CloudShell, or refresh ~/.aws/credentials" >&2; exit 1; }

echo "# Team Model Locker status · $(date -u '+%Y-%m-%d %H:%M:%S UTC') · account $ACCOUNT · $REGION"

echo; echo "## EC2"
IID=$(aws ec2 describe-instances --filters "Name=tag:$KEY,Values=$VALUE" \
  "Name=instance-state-name,Values=pending,running,stopping,stopped" \
  --query 'Reservations[].Instances[0].InstanceId' --output text)
if [ -z "$IID" ] || [ "$IID" = "None" ]; then
  warn "no instance tagged $TAG"
else
  aws ec2 describe-instances --instance-ids "$IID" --query \
    'Reservations[].Instances[].{Id:InstanceId,Name:Tags[?Key==`Name`]|[0].Value,State:State.Name,Type:InstanceType,AZ:Placement.AvailabilityZone,PublicIp:PublicIpAddress,IMDSv2:MetadataOptions.HttpTokens}' \
    --output table
  read -r STATE SYS INST <<< "$(aws ec2 describe-instance-status --instance-ids "$IID" --include-all-instances \
    --query 'InstanceStatuses[0].[InstanceState.Name,SystemStatus.Status,InstanceStatus.Status]' --output text)"
  echo "  state=$STATE system-check=$SYS instance-check=$INST"
  [ "$STATE" = running ] || warn "instance is $STATE"
  [ "$STATE" != running ] || { [ "$SYS" = ok ] && [ "$INST" = ok ]; } || warn "status checks not ok yet"

  echo; echo "## EBS volumes attached to $IID"
  aws ec2 describe-volumes --filters "Name=attachment.instance-id,Values=$IID" \
    --query 'Volumes[].{Id:VolumeId,Name:Tags[?Key==`Name`]|[0].Value,SizeGiB:Size,Type:VolumeType,State:State,Device:Attachments[0].Device}' \
    --output table
  DATA_VOL=$(aws ec2 describe-volumes --filters Name=tag:Name,Values=tml-data --query 'Volumes[0].VolumeId' --output text)
  if [ "$DATA_VOL" = "None" ]; then
    warn "data volume tml-data not found"
  else
    LAST=$(aws ec2 describe-snapshots --owner-ids self --filters "Name=volume-id,Values=$DATA_VOL" \
      --query 'sort_by(Snapshots,&StartTime)[-1].[SnapshotId,StartTime,State]' --output text)
    echo "  latest snapshot of $DATA_VOL: ${LAST:-none}"
  fi
fi

echo; echo "## S3"
[ -n "$BUCKET" ] || BUCKET=tml-artifacts-$ACCOUNT
if aws s3api head-bucket --bucket "$BUCKET" >/dev/null 2>&1; then
  VERS=$(aws s3api get-bucket-versioning --bucket "$BUCKET" --query Status --output text)
  ENC=$(aws s3api get-bucket-encryption --bucket "$BUCKET" \
    --query 'ServerSideEncryptionConfiguration.Rules[0].ApplyServerSideEncryptionByDefault.SSEAlgorithm' --output text)
  BPA=$(aws s3api get-public-access-block --bucket "$BUCKET" \
    --query 'PublicAccessBlockConfiguration.[BlockPublicAcls,IgnorePublicAcls,BlockPublicPolicy,RestrictPublicBuckets]' --output text)
  COUNT=$(aws s3api list-object-versions --bucket "$BUCKET" --prefix artifacts/ --query 'length(Versions || `[]`)' --output text)
  echo "  bucket=$BUCKET versioning=$VERS encryption=$ENC public-access-block=[$(echo $BPA)] object-versions=$COUNT"
  [ "$VERS" = Enabled ] || warn "versioning is not enabled"
  [ "$(echo $BPA)" = "True True True True" ] || warn "Block Public Access is not fully on"
else
  warn "bucket $BUCKET not found"
fi

echo
if [ "$STATUS" -eq 0 ]; then echo "RESULT: healthy"; else echo "RESULT: problems found (see !! lines)"; fi
exit "$STATUS"
