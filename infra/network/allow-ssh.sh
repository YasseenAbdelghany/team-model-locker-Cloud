#!/usr/bin/env bash
# allow-ssh.sh: opens SSH (TCP 22) on tml-web-sg for one team member's /32 address.
#
# Usage    infra/network/allow-ssh.sh <public-ipv4> <member-name>
# Example  infra/network/allow-ssh.sh 41.33.10.20 Ahmed
# Find IP  the member runs: curl -s https://checkip.amazonaws.com
# Exit     0 rule added · 1 bad input or no credentials · 2 tml-web-sg not found
#
# Home IPs change. If a member's SSH suddenly times out, add their new IP and remove the old rule:
#   aws ec2 revoke-security-group-ingress --group-id <sg> --protocol tcp --port 22 --cidr <old-ip>/32
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1

if [ $# -ne 2 ]; then
  sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'
  exit 1
fi
IP=$1
NAME=$2
[[ $IP =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || { echo "Not an IPv4 address: $IP" >&2; exit 1; }
[[ $NAME =~ ^[A-Za-z]+$ ]] || { echo "Use letters only for the member name: $NAME" >&2; exit 1; }

SG=$(aws ec2 describe-security-groups --filters Name=group-name,Values=tml-web-sg \
  --query 'SecurityGroups[0].GroupId' --output text) || exit 1
[ "$SG" != "None" ] || { echo "tml-web-sg not found. Run infra/network/create-network.sh first." >&2; exit 2; }

aws ec2 authorize-security-group-ingress --group-id "$SG" --ip-permissions \
  "IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=$IP/32,Description=SSH-$NAME}]" >/dev/null
echo "SSH allowed from $IP/32 for $NAME on $SG"
