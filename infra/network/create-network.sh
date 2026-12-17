#!/usr/bin/env bash
# create-network.sh: builds the Team Model Locker network in us-east-1 (issues #4 B-02, #10 CORE-02).
#
# Creates  VPC tml-vpc 10.20.0.0/16 with DNS hostnames
#          public subnet  tml-public-1a  10.20.1.0/24 (us-east-1a, auto-assign public IPv4)
#          private subnet tml-private-1a 10.20.2.0/24 (us-east-1a, no public IPs)
#          Internet Gateway tml-igw
#          route table tml-public-rt  (local + 0.0.0.0/0 -> IGW)  on the public subnet
#          route table tml-private-rt (local only, no IGW, no NAT) on the private subnet
#          S3 gateway endpoint tml-s3-endpoint on both route tables (free)
#          security group tml-web-sg: 443 and 80 from anywhere; SSH is added per member by allow-ssh.sh;
#          there is never a rule for 5432 (PostgreSQL) or 8000 (API)
# Input    OWNER (default Yasseen), IDS_FILE (default ~/tml-ids.env)
# Output   the resource IDs, printed and saved to IDS_FILE for allow-ssh.sh and launch-instance.sh
# Run in   AWS CloudShell of the deployment account (credentials are already configured there)
# Exit     0 created · 1 no AWS credentials · 3 tml-vpc already exists (nothing changed)
#
# If it stops halfway, delete tml-vpc in the VPC console (this removes its subnets, route tables,
# endpoint and security group), detach and delete tml-igw, then run the script again.
set -euo pipefail

REGION=us-east-1
AZ=us-east-1a
OWNER=${OWNER:-Yasseen}
IDS_FILE=${IDS_FILE:-$HOME/tml-ids.env}
export AWS_DEFAULT_REGION=$REGION
T="{Key=Project,Value=team-model-locker},{Key=Owner,Value=$OWNER}"
tag() { echo "ResourceType=$1,Tags=[{Key=Name,Value=$2},$T]"; }

aws sts get-caller-identity --query Account --output text >/dev/null 2>&1 \
  || { echo "No AWS credentials. Start the Learner Lab and run this in CloudShell." >&2; exit 1; }

existing=$(aws ec2 describe-vpcs --filters Name=tag:Name,Values=tml-vpc --query 'Vpcs[0].VpcId' --output text)
if [ "$existing" != "None" ]; then
  echo "tml-vpc already exists ($existing). Nothing was created." >&2
  exit 3
fi

echo "Creating VPC..."
VPC=$(aws ec2 create-vpc --cidr-block 10.20.0.0/16 \
  --tag-specifications "$(tag vpc tml-vpc)" --query Vpc.VpcId --output text)
aws ec2 wait vpc-available --vpc-ids "$VPC"
aws ec2 modify-vpc-attribute --vpc-id "$VPC" --enable-dns-hostnames '{"Value":true}'

echo "Creating subnets..."
PUB_SUBNET=$(aws ec2 create-subnet --vpc-id "$VPC" --cidr-block 10.20.1.0/24 --availability-zone $AZ \
  --tag-specifications "$(tag subnet tml-public-1a)" --query Subnet.SubnetId --output text)
aws ec2 modify-subnet-attribute --subnet-id "$PUB_SUBNET" --map-public-ip-on-launch
PRIV_SUBNET=$(aws ec2 create-subnet --vpc-id "$VPC" --cidr-block 10.20.2.0/24 --availability-zone $AZ \
  --tag-specifications "$(tag subnet tml-private-1a)" --query Subnet.SubnetId --output text)

echo "Creating Internet Gateway and route tables..."
IGW=$(aws ec2 create-internet-gateway --tag-specifications "$(tag internet-gateway tml-igw)" \
  --query InternetGateway.InternetGatewayId --output text)
aws ec2 attach-internet-gateway --internet-gateway-id "$IGW" --vpc-id "$VPC"

PUB_RT=$(aws ec2 create-route-table --vpc-id "$VPC" --tag-specifications "$(tag route-table tml-public-rt)" \
  --query RouteTable.RouteTableId --output text)
aws ec2 create-route --route-table-id "$PUB_RT" --destination-cidr-block 0.0.0.0/0 --gateway-id "$IGW" >/dev/null
aws ec2 associate-route-table --route-table-id "$PUB_RT" --subnet-id "$PUB_SUBNET" >/dev/null

PRIV_RT=$(aws ec2 create-route-table --vpc-id "$VPC" --tag-specifications "$(tag route-table tml-private-rt)" \
  --query RouteTable.RouteTableId --output text)
aws ec2 associate-route-table --route-table-id "$PRIV_RT" --subnet-id "$PRIV_SUBNET" >/dev/null

echo "Creating S3 gateway endpoint..."
S3_ENDPOINT=$(aws ec2 create-vpc-endpoint --vpc-id "$VPC" --vpc-endpoint-type Gateway \
  --service-name com.amazonaws.$REGION.s3 --route-table-ids "$PUB_RT" "$PRIV_RT" \
  --tag-specifications "$(tag vpc-endpoint tml-s3-endpoint)" --query VpcEndpoint.VpcEndpointId --output text)

echo "Creating security group..."
SG=$(aws ec2 create-security-group --group-name tml-web-sg --description "Team Model Locker web tier" \
  --vpc-id "$VPC" --tag-specifications "$(tag security-group tml-web-sg)" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id "$SG" --ip-permissions \
  'IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTPS}]' \
  'IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0,Description=Certificate-validation-and-redirect}]' >/dev/null

cat > "$IDS_FILE" <<EOF
VPC=$VPC
PUB_SUBNET=$PUB_SUBNET
PRIV_SUBNET=$PRIV_SUBNET
IGW=$IGW
PUB_RT=$PUB_RT
PRIV_RT=$PRIV_RT
S3_ENDPOINT=$S3_ENDPOINT
SG=$SG
EOF

echo
echo "Network ready. IDs saved to $IDS_FILE:"
cat "$IDS_FILE"
echo
echo "Next: add SSH for each member with infra/network/allow-ssh.sh <ip> <name>, then run infra/ec2/launch-instance.sh"
