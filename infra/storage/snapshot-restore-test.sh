#!/usr/bin/env bash
# snapshot-restore-test.sh: EBS backup and verified restore (issue #11 CORE-03 · R4 · test T5).
#
# Run ON THE EC2 HOST as ec2-user, from /opt/team-model-locker (the LabRole instance profile provides the
# AWS permissions; no keys). Steps, each printed with its result:
#   1. note the known record (latest run) and the marker file /data/RESTORE_CHECK.txt
#   2. stop the db container for a consistent snapshot, snapshot tml-data, wait until completed, start db
#   3. create a NEW volume from the snapshot in the same AZ, attach it as /dev/sdg
#   4. mount it read-only (-o ro,nouuid: it is a clone of a mounted XFS) at /mnt/restore
#   5. verify the marker file, then read the known record from the restored copy with a throw-away PostgreSQL
#   6. clean up: stop the verifier, unmount, detach and delete the test volume (the snapshot is kept as backup)
# Exit  0 restore verified · 1 precondition failed · 2 verification failed
set -euo pipefail
cd /opt/team-model-locker
export AWS_DEFAULT_REGION=us-east-1
IMDS=http://169.254.169.254
T=$(curl -sf -X PUT "$IMDS/latest/api/token" -H 'X-aws-ec2-metadata-token-ttl-seconds: 300')
IID=$(curl -sf -H "X-aws-ec2-metadata-token: $T" "$IMDS/latest/meta-data/instance-id")
AZ=$(curl -sf -H "X-aws-ec2-metadata-token: $T" "$IMDS/latest/meta-data/placement/availability-zone")
VOL=$(aws ec2 describe-volumes --filters Name=tag:Name,Values=tml-data Name=attachment.instance-id,Values="$IID" \
  --query 'Volumes[0].VolumeId' --output text)
[ "$VOL" != "None" ] || { echo "tml-data is not attached to this instance" >&2; exit 1; }
set -a; . ./.env; set +a
step() { echo; echo "== $*"; }

step "1. Known data before the snapshot"
cat /data/RESTORE_CHECK.txt
KNOWN=$(docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At \
  -c "SELECT id || ' ' || name FROM runs ORDER BY created_at DESC LIMIT 1")
echo "latest run: ${KNOWN:-<no runs yet>}"

step "2. Consistent snapshot of $VOL"
docker compose stop db
SNAP=$(aws ec2 create-snapshot --volume-id "$VOL" --description "tml-data T5 restore test $(date -u +%F)" \
  --tag-specifications 'ResourceType=snapshot,Tags=[{Key=Name,Value=tml-data-t5},{Key=Project,Value=team-model-locker}]' \
  --query SnapshotId --output text)
docker compose start db       # the database is back while the snapshot finishes in the background
echo "snapshot $SNAP started; db restarted. Waiting for the snapshot to complete..."
aws ec2 wait snapshot-completed --snapshot-ids "$SNAP"
aws ec2 describe-snapshots --snapshot-ids "$SNAP" \
  --query 'Snapshots[].{Id:SnapshotId,Volume:VolumeId,SizeGiB:VolumeSize,State:State,Started:StartTime}' --output table

step "3. New volume from the snapshot"
NEW=$(aws ec2 create-volume --snapshot-id "$SNAP" --availability-zone "$AZ" --volume-type gp3 \
  --tag-specifications 'ResourceType=volume,Tags=[{Key=Name,Value=tml-restore-test},{Key=Project,Value=team-model-locker}]' \
  --query VolumeId --output text)
aws ec2 wait volume-available --volume-ids "$NEW"
aws ec2 attach-volume --volume-id "$NEW" --instance-id "$IID" --device /dev/sdg >/dev/null
aws ec2 wait volume-in-use --volume-ids "$NEW"
sleep 5
DEV=/dev/$(lsblk -dno NAME,SERIAL | awk -v s="${NEW//-/}" '$2==s{print $1}')
echo "restored volume $NEW attached as $DEV"
lsblk "$DEV"

step "4. Mount it read-only"
sudo mkdir -p /mnt/restore
sudo mount -o ro,nouuid "$DEV" /mnt/restore
df -h /mnt/restore | tail -1

step "5. Verify the restored data"
RESULT=0
if sudo cmp -s /data/RESTORE_CHECK.txt /mnt/restore/RESTORE_CHECK.txt; then
  echo "marker file identical: $(sudo cat /mnt/restore/RESTORE_CHECK.txt)"
else
  echo "marker file differs or is missing"; RESULT=2
fi
sudo rm -rf /tmp/pg-restore-check && sudo cp -a /mnt/restore/postgres /tmp/pg-restore-check
docker run -d --rm --name pg-restore-check -v /tmp/pg-restore-check:/var/lib/postgresql/data postgres:16.16-alpine >/dev/null
for _ in $(seq 1 30); do docker exec pg-restore-check pg_isready -q 2>/dev/null && break; sleep 2; done
RESTORED=$(docker exec pg-restore-check psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At \
  -c "SELECT id || ' ' || name FROM runs ORDER BY created_at DESC LIMIT 1" || true)
echo "latest run in the RESTORED copy: ${RESTORED:-<none>}"
if [ "$RESTORED" = "$KNOWN" ]; then echo "known record found in the restored volume"; else echo "record mismatch"; RESULT=2; fi

step "6. Clean up the test volume (snapshot $SNAP is kept as the backup)"
docker stop pg-restore-check >/dev/null
sudo rm -rf /tmp/pg-restore-check
sudo umount /mnt/restore
aws ec2 detach-volume --volume-id "$NEW" >/dev/null
aws ec2 wait volume-available --volume-ids "$NEW"
aws ec2 delete-volume --volume-id "$NEW"
echo "deleted test volume $NEW"

echo
if [ "$RESULT" -eq 0 ]; then echo "RESULT: snapshot $SNAP restored to a new volume and verified"; else echo "RESULT: verification FAILED"; fi
exit "$RESULT"
