# T8 rehearsal: database stopped (local, 2026-12-17)

Rehearsals on a laptop. The first two runs used the draft stack from PR #35. The graded drill is still to be run on EC2 with Mostafa and Soha.

**Update 2026-12-18:** the drill has since been run on EC2 (PR #40): `/health` 503 through Caddy, recovered with `docker compose start db` in under 40 s; see [test matrix T8](../../testing/test-matrix.md#t8--operational-failure). The local runs below stay as rehearsals.

| Step | Observation |
|---|---|
| Failure | `docker compose stop db` |
| Detection | `https://localhost/health` returned 503 at once; the api container turned **unhealthy** about 62 s later (5 failed checks at a 10 s interval after the first 15 s start period) |
| Diagnosis | `docker compose ps` shows api unhealthy and db exited; `docker compose logs --tail 20 api` shows repeated `GET /health 503` |
| Recovery | `docker compose start db` |
| Recheck | `/health` back to 200 after 52 s and api **healthy** after 63 s |

Note: `restart: unless-stopped` does not restart an unhealthy container, only an exited one. The delay before recovery comes from the API's connection pool retrying; it is worth confirming with Ahmed.

Second local run on the merged branch: unhealthy after about 61 s, healthy again 29 s after `start db`. Recovery time varies between runs (63 s and 29 s), so the EC2 drill should record its own measurement.

Third local run, on the merged stack (`main` at `89e2198`): 503 after 5 s, unhealthy after 59 s; after `start db`, 200 after 27 s and healthy after 35 s. Raw output: [2026-12-17_db-stopped-rehearsal-local_arsany.txt](2026-12-17_db-stopped-rehearsal-local_arsany.txt).
