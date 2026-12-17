# Yasseen Ahmed ElSayed · AWS compute and networking

| | |
|---|---|
| **GitHub** | [@YasseenAbdelghany](https://github.com/YasseenAbdelghany) |
| **You own** | The VPC, subnets, routing, security group, the EC2 host and the team's AWS account |
| **Rubric you carry** | EC2, VPC/networking and IAM (**4 marks**, shared with Muhammed) |
| **Brief requirements** | **R1** EC2, **R2** VPC, network part of **T6**, T1 with Arsany |
| **Your issues** | [#4 B-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4) · [#10 CORE-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) · bonus [#27](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/27) |

## Your mission

You build the **ground everything runs on**: a custom VPC with a public and a private subnet, a locked-down security group, and one EC2 host with Docker, started from your Learner Lab account. You give the team SSH access with their own keys, keep the endpoint working after every lab restart, and **prove** the network boundaries with one allowed and at least two blocked paths.

## Dependencies

| You need | From | When |
|---|---|---|
| SSH **public** key + current IP from each member | Everyone | Kickoff |
| `compose.yaml` and the repo path for the systemd unit | Arsany | Block B |
| Nothing else: you can start immediately | | |

| Others need from you | Who | When |
|---|---|---|
| EC2 public IP, instance ID, SSH access | Muhammed, Arsany, Mostafa | **End of Block A** (critical) |
| Your lab session open on Day 2 (the team's AWS window) | Everyone | Day 2 |
| VPC diagram, route tables, SG evidence | Soha (Milestone B pack) | End of Day 1 |
| T6 network results | Ahmed (ADR-002), Soha | Day 2 |
| A DNS name pointing at the instance | Arsany (HTTPS) | Day 2 |

## Day 1

### Kickoff
- [ ] Confirm the deployment account is yours. Collect every member's public key (`.pub`) and IP (`curl -s https://checkip.amazonaws.com`).

### Block A: network + EC2 ([#4](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4))

Start the Learner Lab, open **CloudShell** (or Git Bash with the credentials from *AWS Details*), and run the steps below. Save them as `infra/network/create-network.sh` in your PR, because they **are** the documentation of what you built.

```bash
#!/usr/bin/env bash
# Creates the Team Model Locker VPC, subnets, routes, IGW, S3 endpoint and security group.
set -euo pipefail
REGION=us-east-1; AZ=us-east-1a
T='{Key=Project,Value=team-model-locker},{Key=Owner,Value=Yasseen}'
tag() { echo "ResourceType=$1,Tags=[{Key=Name,Value=$2},$T]"; }

VPC=$(aws ec2 create-vpc --region $REGION --cidr-block 10.20.0.0/16 \
  --tag-specifications "$(tag vpc tml-vpc)" --query Vpc.VpcId --output text)
aws ec2 modify-vpc-attribute --vpc-id "$VPC" --enable-dns-hostnames '{"Value":true}'

PUB=$(aws ec2 create-subnet --vpc-id "$VPC" --cidr-block 10.20.1.0/24 --availability-zone $AZ \
  --tag-specifications "$(tag subnet tml-public-1a)" --query Subnet.SubnetId --output text)
aws ec2 modify-subnet-attribute --subnet-id "$PUB" --map-public-ip-on-launch
PRIV=$(aws ec2 create-subnet --vpc-id "$VPC" --cidr-block 10.20.2.0/24 --availability-zone $AZ \
  --tag-specifications "$(tag subnet tml-private-1a)" --query Subnet.SubnetId --output text)

IGW=$(aws ec2 create-internet-gateway --tag-specifications "$(tag internet-gateway tml-igw)" \
  --query InternetGateway.InternetGatewayId --output text)
aws ec2 attach-internet-gateway --internet-gateway-id "$IGW" --vpc-id "$VPC"

PUB_RT=$(aws ec2 create-route-table --vpc-id "$VPC" --tag-specifications "$(tag route-table tml-public-rt)" \
  --query RouteTable.RouteTableId --output text)
aws ec2 create-route --route-table-id "$PUB_RT" --destination-cidr-block 0.0.0.0/0 --gateway-id "$IGW"
aws ec2 associate-route-table --route-table-id "$PUB_RT" --subnet-id "$PUB"

PRIV_RT=$(aws ec2 create-route-table --vpc-id "$VPC" --tag-specifications "$(tag route-table tml-private-rt)" \
  --query RouteTable.RouteTableId --output text)
aws ec2 associate-route-table --route-table-id "$PRIV_RT" --subnet-id "$PRIV"   # local route only, no IGW

aws ec2 create-vpc-endpoint --vpc-id "$VPC" --vpc-endpoint-type Gateway \
  --service-name com.amazonaws.$REGION.s3 --route-table-ids "$PUB_RT" "$PRIV_RT" \
  --tag-specifications "$(tag vpc-endpoint tml-s3-endpoint)"

SG=$(aws ec2 create-security-group --group-name tml-web-sg --description "Team Model Locker web tier" \
  --vpc-id "$VPC" --tag-specifications "$(tag security-group tml-web-sg)" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id "$SG" --ip-permissions \
  'IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTPS}]' \
  'IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0,Description=Cert-validation-and-redirect}]'
echo "VPC=$VPC PUB=$PUB PRIV=$PRIV IGW=$IGW PUB_RT=$PUB_RT PRIV_RT=$PRIV_RT SG=$SG"
```

- [ ] Add SSH for **each** member's `/32` (repeat per person):
  ```bash
  aws ec2 authorize-security-group-ingress --group-id "$SG" --ip-permissions \
    'IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=<IP>/32,Description=Yasseen}]'
  ```
  **Never** add rules for `5432` or `8000`.

- [ ] Write `infra/ec2/user-data.sh` (runs once at first boot):
  ```bash
  #!/bin/bash
  set -euxo pipefail
  dnf -y update
  dnf -y install docker git
  systemctl enable --now docker
  usermod -aG docker ec2-user
  # Compose v2 plugin is not in the AL2023 repo: pin a release from github.com/docker/compose/releases
  COMPOSE=v2.X.Y
  mkdir -p /usr/local/lib/docker/cli-plugins
  curl -fsSL "https://github.com/docker/compose/releases/download/${COMPOSE}/docker-compose-linux-x86_64" \
    -o /usr/local/lib/docker/cli-plugins/docker-compose
  chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
  mkdir -p /opt/team-model-locker && chown ec2-user:ec2-user /opt/team-model-locker
  ```
  If `docker compose build` later says it needs **buildx**, install the pinned `buildx-vX.Y.Z.linux-amd64` from github.com/docker/buildx/releases into the same folder as `docker-buildx`.

- [ ] Launch the instance:
  ```bash
  AMI=$(aws ssm get-parameter --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
    --query Parameter.Value --output text)
  aws ec2 run-instances --image-id "$AMI" --instance-type t3.small --key-name vockey \
    --subnet-id "$PUB" --security-group-ids "$SG" \
    --iam-instance-profile Name=LabInstanceProfile \
    --metadata-options HttpTokens=required,HttpEndpoint=enabled \
    --block-device-mappings 'DeviceName=/dev/xvda,Ebs={VolumeSize=16,VolumeType=gp3}' \
    --user-data file://infra/ec2/user-data.sh \
    --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=tml-app},$T]"
  ```
- [ ] SSH in (`ssh -i labsuser.pem ec2-user@<ip>`), check `docker run --rm hello-world` and `docker compose version`.
- [ ] Append every teammate's public key to `/home/ec2-user/.ssh/authorized_keys`.
- [ ] **Post in the team chat:** public IP, instance ID, "SSH is open for you".
- [ ] Save evidence to `docs/evidence/milestone-b/` (use `| tee`):
  ```bash
  aws ec2 describe-route-tables --filters Name=vpc-id,Values=$VPC \
    --query 'RouteTables[].{name:Tags[?Key==`Name`]|[0].Value,routes:Routes[].[DestinationCidrBlock,GatewayId]}' --output json
  aws ec2 describe-security-groups --group-ids $SG --output table
  aws ec2 describe-instances --filters Name=tag:Project,Values=team-model-locker \
    --query 'Reservations[].Instances[].{id:InstanceId,type:InstanceType,az:Placement.AvailabilityZone,ip:PublicIpAddress,imds:MetadataOptions.HttpTokens,profile:IamInstanceProfile.Arn}' --output table
  ```

### Block B: start-at-boot, DNS, docs
- [ ] `infra/ec2/model-locker.service`, installed to `/etc/systemd/system/` and enabled with `sudo systemctl enable model-locker`:
  ```ini
  [Unit]
  Description=Team Model Locker Compose stack
  Requires=docker.service
  After=docker.service network-online.target
  Wants=network-online.target
  RequiresMountsFor=/data

  [Service]
  Type=oneshot
  RemainAfterExit=yes
  WorkingDirectory=/opt/team-model-locker
  ExecStart=/usr/bin/docker compose up -d
  ExecStop=/usr/bin/docker compose down
  TimeoutStartSec=0

  [Install]
  WantedBy=multi-user.target
  ```
- [ ] **DNS name for HTTPS.** Fastest: `<ip-with-dashes>.sslip.io` (for example `3-91-10-20.sslip.io`, no signup; it changes when the IP changes). For a name that stays fixed, use a free dynamic-DNS name and update its IP after each restart. Give the name to Arsany for `SITE_ADDRESS`.
- [ ] `docs/infrastructure/network.md`: a CIDR table, both route tables, the traffic path (user → IGW → EC2 :443 → Caddy → api → db), and every security group rule with its reason.
- [ ] `docs/infrastructure/ec2.md`: AMI ID, why t3.small (2 GiB for Caddy + API + PostgreSQL and image builds), region, AZ, IMDSv2, bootstrap, and a table that logs the **public IP after every restart**.
- [ ] VPC diagram in draw.io → `docs/architecture/network.png` (and the `.drawio` source).

## Day 2: the AWS session (you open it, everyone works in it)

- [ ] Start the lab and the instance → new IP → update DNS and `ec2.md` → tell the team.
- [ ] After Arsany deploys: **stop/start the instance** and show the stack comes back on its own (systemd).
- [ ] Run the network boundary tests (T6) and save each output to `docs/evidence/T6/`:

  | # | Path | Command | Expected |
  |---|---|---|---|
  | 1 | Allowed: laptop → HTTPS → API | `curl -sS -o /dev/null -w '%{http_code}\n' https://<domain>/health` | `200` |
  | 2 | Allowed (internal): api → db | `docker compose exec db pg_isready -U locker` | accepting connections |
  | 3 | Blocked: laptop → PostgreSQL | `nc -vz -w 5 <ip> 5432` (PowerShell: `Test-NetConnection <ip> -Port 5432`) | timeout |
  | 4 | Blocked: laptop → API port | `nc -vz -w 5 <ip> 8000` | timeout |
  | 5 | Blocked: SSH from outside the list | `ssh` from CloudShell or a phone hotspot | timeout |

  Also save `sudo ss -tlnp` from the host: only 22, 80 and 443 listen publicly.
- [ ] Give Soha the command, expected result, actual result and date for each test.
- [ ] Write report §3, the EC2 and VPC part, and help Ahmed with §2.

## Done when

- [ ] Custom VPC with public and private subnets, private route table **without** an IGW route, S3 gateway endpoint.
- [ ] EC2 t3.small, AL2023, IMDSv2 required, LabInstanceProfile attached, stack starts at boot.
- [ ] Security group: 443/80 open, 22 only from team `/32`, nothing for 5432/8000.
- [ ] One allowed and at least two blocked paths recorded with command, expected, actual and date.
- [ ] `infra/network/`, `infra/ec2/`, `network.md`, `ec2.md` and the VPC diagram are merged.
- [ ] Issues #4 and #10 closed; contribution-log rows added.

## Your part in the demo

Part 3, **AWS deployment and security**: the VPC and subnets, the security group rules, live `curl` success and a live blocked `nc` to 5432.

## Questions you must be able to answer

- Why is the EC2 instance in the public subnet and not the private one?
- What does the private subnet add when there is no NAT Gateway?
- Why does a blocked port **time out** instead of being "refused"?
- What happens to the public IP when the lab stops, and how do you handle it?
- Why IMDSv2, and why t3.small rather than t3.micro?
