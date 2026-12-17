# Arsany Refaat Fathy · Docker and deployment

| | |
|---|---|
| **GitHub** | [@ArsanyRefaat](https://github.com/ArsanyRefaat) |
| **You own** | The Dockerfile, `compose.yaml`, `.env.example`, Caddy, the deployment on EC2, and the artifact records API |
| **Rubric you carry** | Docker engineering, multi-container setup and EC2 deployment (**4 marks**) |
| **Brief requirements** | **R6** Docker · tests **T1, T2, T3, T8** |
| **Your issues** | [#6 B-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/6) · [#12 CORE-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/12) · [#18 APP-01b](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/18) · bonus [#28](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/28) |

## Your mission

You turn the code into a **running system**: first locally, so the whole team can develop against the same stack, then on EC2 behind HTTPS. Three cooperating containers (Caddy → FastAPI → PostgreSQL), only the proxy published, the database on an internal network with its data on EBS, an image that is multi-stage and non-root, and **measured** proof that those choices made the image better.

## Dependencies

| You need | From | When |
|---|---|---|
| Folder layout, start command, env var names | Ahmed | Kickoff |
| App skeleton merged to `main` | Ahmed | Middle of Block A (use a stub `/health` until then) |
| EC2 IP and SSH access | Yasseen | End of Block A |
| `/data/postgres` mounted, bucket name | Muhammed | End of Block A |
| `storage.py` and `auth.py` | Muhammed | Block B |
| DNS name for Caddy | Yasseen | Day 2 |

| Others need from you | Who | When |
|---|---|---|
| `compose.yaml` + `.env.example` on `main` (everyone runs the stack) | Everyone | **End of Block A** (critical) |
| Before/after image size and build time | Ahmed (ADR-003) | End of Day 1 |
| The deployed stack on EC2 | Everyone (all tests) | Start of the Day 2 AWS session |
| Docker evidence T2, T3, failure drill T8 | Soha, Mostafa | Day 2 |

## Day 1

### Kickoff
- [ ] Agree with Ahmed: app code in `app/src/locker/`, start command `uvicorn locker.main:app --host 0.0.0.0 --port 8000`, variable names from [api-contract.md](../architecture/api-contract.md#configuration).

### Block A: the local stack ([#6](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/6))
- [ ] Branch `docker/6-compose-stack`.
- [ ] **`app/Dockerfile` v1 (single-stage, root)**, written by you. It must:
  - start `FROM` a pinned `python:3.12-slim` tag
  - copy `requirements.txt` first, `pip install --no-cache-dir`, then copy the source (layer caching)
  - set `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`, `PYTHONPATH=/app/src`
  - `EXPOSE 8000` and start uvicorn
- [ ] **Measure v1 now** (this is your "before"):
  ```bash
  time docker build --no-cache -t tml-api:v1-single ./app      # run 3 times, note real time
  docker image ls tml-api                                       # note SIZE
  ```
- [ ] `app/.dockerignore`: `.git`, `.venv`, `__pycache__`, `*.pyc`, `.env`, `tests/`, `*.md`.
- [ ] **`compose.yaml`** (repo root) with `api` and `db`:
  - `db`: pinned `postgres:16-…-alpine`, env from `.env`, `${PG_DATA_DIR:-pgdata}:/var/lib/postgresql/data`, `./db/init:/docker-entrypoint-initdb.d:ro`, health check `pg_isready`, **no `ports:`**
  - `api`: `build: ./app`, `env_file: .env`, `depends_on: {db: {condition: service_healthy}}`, health check on `/health`, `ports: ["127.0.0.1:8000:8000"]` for now
  - `restart: unless-stopped` on both
  - a top-level `volumes: {pgdata: {}}` (used locally; on EC2 `PG_DATA_DIR=/data/postgres` turns it into a bind mount)
- [ ] Health checks (the slim image has no curl):
  ```yaml
  # api
  test: ["CMD", "python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"]
  # db
  test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
  ```
- [ ] **`.env.example`**: every variable from the contract with placeholders (`change-me`). Never real values.
- [ ] Check it from a clean folder:
  ```bash
  cp .env.example .env && docker compose up -d --build
  docker compose ps                     # both "healthy"
  curl -s localhost:8000/health
  docker compose port db 5432           # prints nothing = not published ✔
  ```
- [ ] Merge, then post "compose is on main, run `docker compose up -d --build`".

### Block B: production image + Caddy ([#12](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/12)), then the artifact API
- [ ] **`app/Dockerfile` v2: multi-stage + non-root.**
  - stage `builder`: create a venv in `/opt/venv`, install requirements into it
  - stage `runtime`: fresh `python:3.12-slim`, `COPY --from=builder /opt/venv /opt/venv`, copy the source, `useradd -u 10001 app`, `USER app`, `HEALTHCHECK`, same start command
- [ ] **Measure v2** the same way (`tml-api:v2-multi`), plus a warm rebuild after changing one line of code. Write the table to `docs/decisions/measurements/docker-build.md` (machine, method, 3 runs each) and send it to Ahmed.
- [ ] Add the **`proxy`** service: pinned `caddy:2.x` image, `ports: ["80:80", "443:443"]`, `./proxy/Caddyfile:/etc/caddy/Caddyfile:ro`, named volumes `caddy_data:/data` and `caddy_config:/config` (keeps certificates across recreation).
  ```caddyfile
  {$SITE_ADDRESS} {
      encode gzip
      reverse_proxy api:8000
  }
  ```
- [ ] Networks: `frontend` (proxy, api) and `backend` with `internal: true` (api, db). Remove the `api` port mapping; **only `proxy` publishes ports**.
- [ ] Locally use `SITE_ADDRESS=localhost` and test with `curl -k https://localhost/health`.
- [ ] **Artifact API** ([#18](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/18)) once Muhammed's `storage.py` and `auth.py` land: `routers/artifacts.py` with the seven endpoints in the contract (pending → commit → committed/failed, history, download, restore), tested with `storage.py` mocked. Pair with Muhammed if time is short.

## Day 2: deploy on EC2 (start of the AWS session)

```bash
ssh ec2-user@<ip>
cd /opt/team-model-locker
git clone https://github.com/YasseenAbdelghany/team-model-locker-Cloud.git .
cp .env.example .env && nano .env      # real passwords, PG_DATA_DIR=/data/postgres,
                                       # S3_BUCKET=<from Muhammed>, SITE_ADDRESS=<from Yasseen>
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 proxy    # watch the certificate being issued
sudo systemctl enable --now model-locker   # with Yasseen
```

- [ ] **T1:** from your laptop, complete Workflow 2 through `https://<domain>` (create run → leaderboard → promote) with Ahmed and Mostafa.
- [ ] **T2:** save `docker compose ps`, `docker compose logs --tail 30 api`, and `docker inspect --format '{{json .State.Health}}' <api-container>` to `docs/evidence/T2/`.
- [ ] **T3** with Muhammed: same record before and after `docker compose up -d --force-recreate`.
- [ ] **T8 failure drill** with Mostafa and Soha. For example, stop the database and watch the API go unhealthy:
  ```bash
  docker compose stop db          # failure
  docker compose ps               # api becomes unhealthy (detection)
  docker compose logs --tail 20 api   # connection refused to db (diagnosis)
  docker compose start db         # recovery
  curl -sk https://<domain>/health    # recheck → 200, note how many seconds it took
  ```
- [ ] Check the image runs as non-root: `docker compose exec api id` → `uid=10001`.
- [ ] Write the README *AWS deployment* section with Soha, and report §3 (Docker).

## Done when

- [ ] Student-authored multi-stage, non-root Dockerfile with a health check; `.dockerignore`; `.env.example`.
- [ ] Three services cooperate; only `proxy` publishes ports; `db` is on an internal network with its data on EBS.
- [ ] Before/after measurement recorded with method.
- [ ] Clean checkout on EC2 comes up healthy and survives a reboot.
- [ ] T1, T2, T3, T8 evidence saved.
- [ ] Issues #6, #12, #18 closed; contribution-log rows added.

## Your part in the demo

Parts 2 and 4: the **live workflow** through the EC2 URL, then **Docker**: `compose ps` with health, logs, the non-root user, the measurement table, and a live failure-and-recovery.

## Questions you must be able to answer

- Why multi-stage? What exactly did it remove from the final image, and how much smaller is it?
- Why must the app not run as root inside the container?
- How does `api` find `db` (Compose DNS) and why can't the internet reach `db`?
- What is the difference between `restart`, `down`/`up` and `--force-recreate`, and which keeps the data?
- Why is Caddy's `/data` volume persisted?
