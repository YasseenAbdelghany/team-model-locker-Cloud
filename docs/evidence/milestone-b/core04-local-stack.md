# CORE-04 local check: Caddy + FastAPI + PostgreSQL (2026-12-17)

> **This page describes the draft stack from PR #35, which was not merged.** `main` uses the stack from PR #37. For that version see [the merged-stack checks](../T2/2026-12-17_merged-stack-checks-local_arsany.txt), [pytest, 55 passed](../tests/2026-12-17_pytest-containers_arsany.txt), [both workflows with a mock S3, 29 checks passed](../tests/2026-12-17_e2e-workflows-compose-local_arsany.txt), [persistence](../T3/2026-12-17_recreate-persistence-local_arsany.txt) and [the failure rehearsal](../T8/2026-12-17_db-stopped-rehearsal-local_arsany.txt).

Draft `compose.yaml`, `app/Dockerfile`, `proxy/Caddyfile` and `.env.example` with `SITE_ADDRESS=localhost`, and Ahmed's `origin/feat/20-runs-validation` app code copied in on a throwaway branch. Docker Desktop, Engine 29.9.3. Raw output: `docs/evidence/T2/core-04-local/`. **Local only; the EC2 deployment, systemd and EBS parts of CORE-04 are not done.**

| Check | Result |
|---|---|
| Stack start | api, db healthy; proxy up; proxy waits for api to be healthy |
| `curl -k https://localhost/health` | 200 `{"status":"ok"}` |
| `http://localhost/health` | 308 redirect to HTTPS (Caddy default) |
| Published ports | only `proxy`: 80 and 443. `api` shows `8000/tcp` and `db` `5432/tcp` with no host mapping; `localhost:8000` refuses connections |
| Image user | `uid=10001(app)`; writing to `/app` is denied |
| Networks | `tml-backend` has `internal=true`; from `db` an outbound HTTP request fails, from `api` (also on `tml-frontend`) it returns 200 |
| Workflow through the proxy | `POST /runs` with a bearer token 201 via `https://localhost` |
| `docker compose restart api` | back to 200 |
| `docker compose up -d --force-recreate` | the same run is returned afterwards; `caddy_data` and `caddy_config` volumes kept |

## Re-test on the merged branch (same day, after `origin/main` was merged in)

Branch `docker/12-multistage-caddy` with `origin/main` merged (includes Ahmed's `feat/3-runs-api` app code from PR #31, no token auth yet). `docker compose config` passes. Results: `https://localhost/health` 200; `localhost:8000` refuses connections; `uid=10001(app)`; `tml-backend` internal and `db` has no route out; `POST` and `GET /runs/<id>` through the proxy worked; the same run was returned after `restart api` and `up -d --force-recreate`; Caddy volumes kept. Stopping `db` gave 503 and an unhealthy api after about 61 s; after `start db` the stack was healthy again in 29 s (63 s in the first run, so recovery time varies).

Not covered: real certificate issuance (needs the DNS name and open ports on EC2), data on EBS, reboot with systemd, measurements on the instance.

**Update 2026-12-18:** certificate issuance, data on EBS and the image measurements were since done on EC2 by Yasseen (PRs #40, #41; [test matrix](../../testing/test-matrix.md), [docker-build.md](../../decisions/measurements/docker-build.md)). An EC2 stop/start with systemd is not recorded in the evidence yet.
