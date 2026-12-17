# 3 · Implementation: Docker

*Draft by Arsany Refaat Fathy (CORE-04, #12) for Soha to integrate with the other §3 parts. Results are labelled by where they were produced: **EC2** (the AWS run of 2026-12-17, recorded by Yasseen in the test matrix), **local** (a laptop) or **rehearsal** (a simulated host).*

## Three cooperating containers

| Service | Image | Networks | Published ports | Data |
|---|---|---|---|---|
| `proxy` | `caddy:2.11.9-alpine` | `frontend` | 80, 443 | Certificates in the `caddy_data` volume |
| `api` | Built from `app/Dockerfile` | `frontend`, `backend` | none | none |
| `db` | `postgres:16.16-alpine` | `backend` | none | `PG_DATA_DIR`: a named volume locally, `/data/postgres` on the EBS volume on EC2 |

Caddy terminates HTTPS and forwards to `api:8000`; the API reaches PostgreSQL at `db:5432`. Both names are resolved by Compose's internal DNS, so no IP address is configured anywhere. The `backend` network is declared `internal: true`: the database has no route to the internet in either direction, independently of the EC2 security group. The API also joins `frontend` because it needs an outbound route to S3.

Start order follows health, not just process start: `api` waits until `pg_isready` succeeds, and `proxy` waits until the API's `/health` endpoint has completed a query on the database.

## The API image

The Dockerfile has two stages. The builder installs the pinned requirements into a virtual environment; the runtime stage copies only that environment and the source code onto a fresh `python:3.12.15-slim-bookworm`. `requirements.txt` is copied before the source, so a code change does not reinstall the dependencies.

The container runs as uid 10001. The code belongs to root, so a compromised API process cannot rewrite the application. The health check is part of the image and uses Python, because the slim image has no `curl`.

**What the measurements show.** On the EC2 host the multi-stage image is 194 MB against 204 MB for our single-stage baseline on the same slim base, and a cold build takes 18.1 s against 15.4 s (*measured*, EC2, one run each). Every dependency installs from a prebuilt wheel, so there is no compiler to leave behind and the size gain is small. The main gain is the non-root user with read-only code. The large reduction reported in §4.3 compares against a full `python:3.12` base, so most of it comes from the choice of base image and the layer order. Numbers and method: `docs/decisions/measurements/docker-build.md`.

Open point: the measurement table and ADR-003 list pip, setuptools and wheel as absent from the final image. They are removed from the virtual environment, but a local check found the base image's own `pip` at `/usr/local/bin/pip` (*measured*, local). `tests/smoke/stack.sh` now prints which packaging tools the running image contains, so this can be confirmed on EC2.

## Configuration and secrets

Compose reads `.env`, which Git ignores. `compose.yaml` passes the API only the variables it uses and builds `DATABASE_URL` from the `POSTGRES_*` values, so the two cannot drift apart. On EC2, `infra/ec2/deploy.sh` generates random secrets on the host. There are no AWS keys in the configuration: the API uses the instance role.

## Restart, recreation and data

| Action | Containers | Data |
|---|---|---|
| `docker compose restart api` | Same container, new process | Kept |
| `docker compose up -d --force-recreate` | New containers | Kept, it lives outside the containers |
| `docker compose down`, then `up -d` | Removed, then new | Kept |
| `docker compose down -v` | Removed | **Named volumes deleted**; never used on EC2 |

`restart: unless-stopped` restarts a container whose process exits. It does not restart one that is merely unhealthy, which is why the failure drill checks both the container state and `/health`.

## Deployment on EC2

The stack was deployed on `tml-app` on 2026-12-17 with `infra/ec2/deploy.sh`: three healthy containers, a Let's Encrypt certificate for `54-161-56-181.sslip.io`, and T1, T2, T3 and T8 passing (*EC2*, see the test matrix). After the repository is cloned to `/opt/team-model-locker`, `infra/ec2/deploy.sh` creates `.env` with random secrets, checks that the EBS volume is mounted at `/data`, points Caddy at the instance's current public IP, builds and starts the stack, and enables a systemd unit that does the same at every boot. `tests/smoke/stack.sh` then checks the running stack (T2) and can recreate the containers (T3) and stop the database (T8).

The deployment was also rehearsed in a Docker-in-Docker container standing in for the instance, with fake AWS and metadata answers and an XFS image as the EBS volume (evidence in `docs/evidence/T3/`). Without `/data` the script stopped as designed; with it, the stack came up healthy, a second run kept the secrets, and `stack.sh` passed every check. The drill showed `503` after 5 s, an unhealthy API after 59 s, and recovery 22 s after the database was started again (*measured*, on the laptop).

The rehearsal also found a gap in the start-at-boot path. The script enables the unit but does not start it, so its `ExecStop` (`docker compose down`) never runs at shutdown, and Docker restarts the old containers on its own at the next boot. When Docker started before `/data` was mounted, PostgreSQL created an empty database on the root disk while `/health` stayed at 200, and the known record was missing. With the unit started, the containers were removed at shutdown and the data was intact. On the live instance the runbook records the unit working at boot, so it is now started at every boot and stops the stack at shutdown. The gap therefore affects the first shutdown after a fresh deployment, and any shutdown where `ExecStop` does not run, such as a crash. The README now includes a one-off `sudo systemctl start model-locker` step and the recovery command. A permanent fix, starting the unit in `deploy.sh` or making Docker wait for `/data`, is proposed to the script's owner (CORE-02).
