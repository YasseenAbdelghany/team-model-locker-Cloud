#!/bin/bash
# user-data.sh: first-boot bootstrap for the Team Model Locker EC2 host (Amazon Linux 2023).
#
# Installs Docker and Git from the AL2023 repositories, plus pinned Docker Compose v2 and buildx
# plugins (AL2023 does not package them), verified against their published SHA-256 checksums.
# Enables Docker at boot, lets ec2-user run docker, and prepares /opt/team-model-locker for the repo.
#
# Runs once as root through EC2 user data. Log: /var/log/cloud-init-output.log
# Check it worked:  docker compose version && docker buildx version
set -euxo pipefail

COMPOSE_VERSION=v5.8.1
COMPOSE_SHA256=cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359
BUILDX_VERSION=v0.39.1
BUILDX_SHA256=903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4
PLUGINS=/usr/local/lib/docker/cli-plugins

dnf -y update
dnf -y install docker git
systemctl enable --now docker
usermod -aG docker ec2-user

mkdir -p "$PLUGINS"
curl -fsSL -o "$PLUGINS/docker-compose" \
  "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64"
curl -fsSL -o "$PLUGINS/docker-buildx" \
  "https://github.com/docker/buildx/releases/download/${BUILDX_VERSION}/buildx-${BUILDX_VERSION}.linux-amd64"
echo "${COMPOSE_SHA256}  $PLUGINS/docker-compose" | sha256sum -c -
echo "${BUILDX_SHA256}  $PLUGINS/docker-buildx" | sha256sum -c -
chmod +x "$PLUGINS/docker-compose" "$PLUGINS/docker-buildx"

mkdir -p /opt/team-model-locker
chown ec2-user:ec2-user /opt/team-model-locker
