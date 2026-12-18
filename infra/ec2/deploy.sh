#!/usr/bin/env bash
# deploy.sh: deploy or update the Compose stack on the EC2 host (issues #12 CORE-04, #10 CORE-02).
#
# Run as ec2-user (Session Manager: `sudo su - ec2-user`, or SSH):
#   bash /opt/team-model-locker/infra/ec2/deploy.sh
# Steps  1. git pull the latest main
#        2. first run only: create .env from .env.example with random secrets, PG_DATA_DIR on EBS, the bucket
#           name of this account (no secret is ever committed; .env is chmod 600 and ignored by Git)
#        3. require the EBS data volume at /data (see infra/storage/ebs-mount.sh)
#        4. point SITE_ADDRESS at this session's public IP, build and start the stack, wait for health
#        5. install, enable and start model-locker.service, and make docker.service wait for /data
# Exit   0 healthy · 1 a precondition failed · 2 the API did not become healthy
set -euo pipefail
APP_DIR=/opt/team-model-locker
cd "$APP_DIR"

echo "== 1. Update the code"
git pull --ff-only

if [ ! -f .env ]; then
  echo "== 2. Create .env with random secrets"
  ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
  pw=$(python3 -c "import secrets,string; a=string.ascii_letters+string.digits; print(''.join(secrets.choice(a) for _ in range(32)))")
  tok() { python3 -c "import secrets; print(secrets.token_urlsafe(32))"; }
  cp .env.example .env
  sed -i -e "s#^POSTGRES_PASSWORD=.*#POSTGRES_PASSWORD=$pw#" \
         -e "s#^PG_DATA_DIR=.*#PG_DATA_DIR=/data/postgres#" \
         -e "s#^S3_BUCKET=.*#S3_BUCKET=tml-artifacts-$ACCOUNT#" \
         -e "s#^SEED_LEAD_TOKEN=.*#SEED_LEAD_TOKEN=$(tok)#" \
         -e "s#^SEED_MEMBER_TOKEN=.*#SEED_MEMBER_TOKEN=$(tok)#" .env
  chmod 600 .env
  echo "   .env created (chmod 600). Demo tokens: grep SEED_ $APP_DIR/.env   (never screenshot them)"
else
  echo "== 2. .env exists: keeping its secrets"
fi

echo "== 3. Check the EBS data volume"
findmnt -rn /data >/dev/null || { echo "/data is not mounted. Run: sudo bash infra/storage/ebs-mount.sh" >&2; exit 1; }
df -h /data | tail -1

echo "== 4. Start the stack"
bash infra/ec2/refresh-site-address.sh .env
docker compose up -d --build
for _ in $(seq 1 60); do
  status=$(docker inspect --format '{{.State.Health.Status}}' team-model-locker-api-1 2>/dev/null || true)
  [ "$status" = "healthy" ] && break
  sleep 3
done
docker compose ps
[ "${status:-}" = "healthy" ] || { echo "API not healthy. Check: docker compose logs --tail 50 api" >&2; exit 2; }

echo "== 5. Start at boot"
sudo cp infra/ec2/model-locker.service /etc/systemd/system/model-locker.service
# Docker itself waits for /data, so its own container restarts at boot never see an unmounted volume.
sudo install -D -m 644 infra/ec2/docker-wait-for-data.conf /etc/systemd/system/docker.service.d/10-wait-for-data.conf
sudo systemctl daemon-reload
sudo systemctl reset-failed model-locker 2>/dev/null || true
# Started as well as enabled, so systemd runs its ExecStop (compose down) at the next shutdown.
sudo systemctl enable --now model-locker >/dev/null
systemctl is-enabled model-locker
systemctl is-active model-locker
systemctl show docker -p RequiresMountsFor

SITE=$(grep '^SITE_ADDRESS=' .env | cut -d= -f2)
echo
echo "Deployed. Open https://$SITE/health  and the API docs at https://$SITE/docs"
echo "The first HTTPS request can take ~30 s while Caddy obtains the certificate: docker compose logs proxy"
