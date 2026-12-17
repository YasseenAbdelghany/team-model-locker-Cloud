# B-04 local Compose check (2026-12-17)

Real `app/Dockerfile` + `compose.yaml` + `.env.example` (copied to `.env`) with Ahmed's `origin/feat/3-runs-api` merged on a throwaway local branch. Docker Desktop, Engine 29.9.3, Compose 5.7.0. Raw output: `docs/evidence/T2/`.

| Check | Result |
|---|---|
| `docker compose up -d --build` | api and db both **healthy**, about 80 s including the first build |
| `curl localhost:8000/health` | `{"status":"ok"}` HTTP 200 |
| DB not published | `docker compose ps` shows `5432/tcp` only (no host mapping). `docker compose port db 5432` prints `:0` on Compose 5.7, not an empty line, meaning no host port |
| API published | `127.0.0.1:8000->8000/tcp` only |
| `POST /runs` with the two seeded versions | 201, returned a run id |
| `GET /runs/<id>` | 200, same body |
| Row in PostgreSQL | `select id,name from runs` returned the run |
| `docker compose down` then `up -d` (volume kept) | same run returned, HTTP 200 |
| `docker compose stop db` | `/health` 503 immediately; api reported **unhealthy** about 62 s later |
| `docker compose start db` | `/health` back to 200 and api **healthy** 85 s after the restart |
| Image user | root (`uid=0`), as intended for the baseline |

## Not covered

- `feat/20-runs-validation` (token auth on `/runs`, `003_runs_indexes.sql`) not tested.
- Simulated S3 fields only; no AWS involved.
- Nothing run on EC2 (CORE-04).
