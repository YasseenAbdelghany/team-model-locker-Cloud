# T8 rehearsal: database stopped (local, 2026-12-17)

Rehearsal on the local final stack. The graded drill is still to be run on EC2 with Mostafa and Soha.

| Step | Observation |
|---|---|
| Failure | `docker compose stop db` |
| Detection | `https://localhost/health` returned 503 at once; the api container turned **unhealthy** about 62 s later (5 failed checks at a 10 s interval after the first 15 s start period) |
| Diagnosis | `docker compose ps` shows api unhealthy and db exited; `docker compose logs --tail 20 api` shows repeated `GET /health 503` |
| Recovery | `docker compose start db` |
| Recheck | `/health` back to 200 after 52 s and api **healthy** after 63 s |

Note: `restart: unless-stopped` does not restart an unhealthy container, only an exited one. The delay before recovery comes from the API's connection pool retrying; it is worth confirming with Ahmed.

Second local run on the merged branch: unhealthy after about 61 s, healthy again 29 s after `start db`. Recovery time varies between runs (63 s and 29 s), so the EC2 drill should record its own measurement.
