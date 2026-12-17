#!/usr/bin/env bash
# ebs-create-attach.sh: separate EBS data volume for PostgreSQL (issue #11 CORE-03 · R4).
#
# Creates  tml-data, 10 GiB gp3, in us-east-1a (the instance's AZ), tagged, and attaches it to tml-app as
#          /dev/sdf (it appears inside the instance as /dev/nvme1n1 on t3).
# Run in   CloudShell. Then, ON THE INSTANCE, run infra/storage/ebs-mount.sh to format and mount it at /data.
# Input    IDS_FILE (default ~/tml-ids.env with INSTANCE_ID), OWNER (default Yasseen)
# Exit     0 attached · 1 missing input · 3 tml-data already exists (nothing changed)
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1
IDS_FILE=${IDS_FILE:-$HOME/tml-ids.env}
OWNER=${OWNER:-Yasseen}
[ -f "$IDS_FILE" ] || { echo "$IDS_FILE not found." >&2; exit 1; }
# shellcheck source=/dev/null
source "$IDS_FILE"
[ -n "${INSTANCE_ID:-}" ] || { echo "INSTANCE_ID missing in $IDS_FILE" >&2; exit 1; }

existing=$(aws ec2 describe-volumes --filters Name=tag:Name,Values=tml-data \
  --query 'Volumes[0].VolumeId' --output text)
[ "$existing" = "None" ] || { echo "tml-data already exists ($existing)." >&2; exit 3; }

AZ=$(aws ec2 describe-instances --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[0].Instances[0].Placement.AvailabilityZone' --output text)
VOL=$(aws ec2 create-volume --availability-zone "$AZ" --size 10 --volume-type gp3 \
  --tag-specifications "ResourceType=volume,Tags=[{Key=Name,Value=tml-data},{Key=Project,Value=team-model-locker},{Key=Owner,Value=$OWNER}]" \
  --query VolumeId --output text)
echo "Created $VOL in $AZ, waiting until available..."
aws ec2 wait volume-available --volume-ids "$VOL"
aws ec2 attach-volume --volume-id "$VOL" --instance-id "$INSTANCE_ID" --device /dev/sdf >/dev/null
aws ec2 wait volume-in-use --volume-ids "$VOL"
echo "DATA_VOLUME=$VOL" >> "$IDS_FILE"

aws ec2 describe-volumes --volume-ids "$VOL" \
  --query 'Volumes[].{Id:VolumeId,SizeGiB:Size,Type:VolumeType,AZ:AvailabilityZone,State:State,Device:Attachments[0].Device,Instance:Attachments[0].InstanceId}' \
  --output table
echo "Next, on the instance: sudo bash /opt/team-model-locker/infra/storage/ebs-mount.sh"
