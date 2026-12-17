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

### Block A: network + EC2 ([#4](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4)) · about 30 minutes

Everything is scripted in the repo, so the scripts are also the documentation of what you built.

**1. Open CloudShell** (AWS console → the CloudShell icon at the top, region `us-east-1`). Your lab credentials are already configured there. Check first: `aws sts get-caller-identity` must show `assumed-role/voclabs/…`. Do **not** run these scripts in the Learner Lab terminal: its AWS CLI answers as `assumed-role/runserver`, the lab platform's own server, not our account.

**2. Build the network** with [create-network.sh](../../infra/network/create-network.sh):
```bash
git clone https://github.com/YasseenAbdelghany/team-model-locker-Cloud.git
cd team-model-locker-Cloud
bash infra/network/create-network.sh | tee ~/create-network.txt
```
It creates the VPC, both subnets, the IGW, both route tables, the S3 endpoint and `tml-web-sg` (443 and 80 only), and saves every ID to `~/tml-ids.env`. CloudShell keeps its home folder between sessions.

**3. Open SSH for each member** with [allow-ssh.sh](../../infra/network/allow-ssh.sh), using the IPs from the kickoff:
```bash
bash infra/network/allow-ssh.sh <your-ip> Yasseen
bash infra/network/allow-ssh.sh <ahmed-ip> Ahmed       # repeat for every member
```
**Never** add rules for `5432` or `8000`.

**4. Launch the EC2 host** with [launch-instance.sh](../../infra/ec2/launch-instance.sh):
```bash
bash infra/ec2/launch-instance.sh | tee ~/launch-instance.txt
```
It launches a t3.small with Amazon Linux 2023, IMDSv2 required, LabInstanceProfile and a 16 GiB gp3 root. At first boot, [user-data.sh](../../infra/ec2/user-data.sh) installs Docker, Git, Compose v5.8.1 and buildx v0.39.1, with checksums verified.

**5. Connect** after about 3 minutes, when the bootstrap has finished:

| From | How |
|---|---|
| Learner Lab terminal (beside the lab instructions) | `ssh -i ~/.ssh/labsuser.pem ec2-user@<ip>` (the key is already there) |
| Your Windows laptop | AWS Details → **Download PEM**, then in PowerShell: `icacls labsuser.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"` and `ssh -i labsuser.pem ec2-user@<ip>` |
| Browser only | EC2 console → the instance → **Connect → Session Manager** (works because LabRole is attached) |

Check: `docker compose version && docker buildx version && docker run --rm hello-world`

**6. Give the team access:** append each member's public key as one line to `/home/ec2-user/.ssh/authorized_keys`, then post the public IP and instance ID in the team chat.

**7. Evidence** for `docs/evidence/milestone-b/`. Run this in CloudShell, then use *Actions → Download file* to copy the files into the repo:
```bash
source ~/tml-ids.env
aws ec2 describe-route-tables --filters Name=vpc-id,Values=$VPC \
  --query 'RouteTables[].{name:Tags[?Key==`Name`]|[0].Value,routes:Routes[].[DestinationCidrBlock,GatewayId]}' \
  --output json | tee ~/route-tables.txt
aws ec2 describe-security-groups --group-ids $SG --output table | tee ~/security-group.txt
aws ec2 describe-instances --instance-ids $INSTANCE_ID \
  --query 'Reservations[].Instances[].{id:InstanceId,type:InstanceType,az:Placement.AvailabilityZone,ip:PublicIpAddress,imds:MetadataOptions.HttpTokens,profile:IamInstanceProfile.Arn}' \
  --output table | tee ~/instance.txt
```

### Block B: start-at-boot, DNS, docs
- [ ] Once Arsany's stack is on the instance, install [model-locker.service](../../infra/ec2/model-locker.service) (the install commands are in its header). The lab starts stopped instances again at the next session; this unit brings the stack back with them.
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
