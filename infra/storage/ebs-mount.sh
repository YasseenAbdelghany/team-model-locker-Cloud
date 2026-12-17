#!/usr/bin/env bash
# ebs-mount.sh: format (first time only) and mount the EBS data volume at /data (issue #11 CORE-03 · R4).
#
# Run ON THE INSTANCE as root:  sudo bash infra/storage/ebs-mount.sh
# - Finds the unformatted or already-XFS 10 GiB disk that is not the root disk.
# - Formats it with XFS ONLY if it holds no filesystem (never wipes existing data).
# - Mounts it at /data and adds an /etc/fstab entry by UUID with nofail, so it returns after every reboot.
# - Creates /data/postgres for the database (the mount root holds lost+found, which initdb refuses).
# Exit  0 mounted · 1 not root or no candidate disk
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo." >&2; exit 1; }
MOUNT=/data

if findmnt -rn "$MOUNT" >/dev/null; then
  echo "$MOUNT is already mounted:"; findmnt "$MOUNT"; df -h "$MOUNT"; exit 0
fi

ROOT_DISK=$(lsblk -no PKNAME "$(findmnt -rno SOURCE /)")
DEV=""
for d in $(lsblk -dno NAME,TYPE | awk '$2=="disk"{print $1}'); do
  [ "$d" = "$ROOT_DISK" ] && continue
  if [ -z "$(lsblk -no MOUNTPOINT "/dev/$d" | tr -d '[:space:]')" ]; then DEV=/dev/$d; break; fi
done
[ -n "$DEV" ] || { echo "No unmounted data disk found. Is tml-data attached? (lsblk)" >&2; lsblk; exit 1; }
echo "Data disk: $DEV"

FSTYPE=$(blkid -o value -s TYPE "$DEV" || true)
if [ -z "$FSTYPE" ]; then
  echo "No filesystem on $DEV: formatting with XFS (first use)."
  mkfs -t xfs "$DEV"
elif [ "$FSTYPE" != "xfs" ]; then
  echo "$DEV already has a $FSTYPE filesystem; refusing to touch it." >&2; exit 1
else
  echo "$DEV already holds an XFS filesystem: keeping its data."
fi

UUID=$(blkid -o value -s UUID "$DEV")
mkdir -p "$MOUNT"
grep -q "UUID=$UUID" /etc/fstab || echo "UUID=$UUID  $MOUNT  xfs  defaults,nofail  0  2" >> /etc/fstab
mount "$MOUNT"
mkdir -p "$MOUNT/postgres"
echo "restore-check written $(date -u '+%Y-%m-%dT%H:%M:%SZ')" > "$MOUNT/RESTORE_CHECK.txt"

echo
findmnt "$MOUNT"
df -h "$MOUNT"
grep "$MOUNT" /etc/fstab
