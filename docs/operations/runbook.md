# Operations runbook

**Owner:** Mostafa Mohamed Ahmed, with Arsany and Yasseen · **Issue:** CORE-05

> Skeleton. Replace every *to fill* with the verified command and expected output.

## Start of a lab session

| # | Step | Command | Expected |
|---|---|---|---|
| 1 | Start the Learner Lab and wait for the green light | Console | Credit shown; note it in the cost log |
| 2 | Start the instance | *to fill* | `running` |
| 3 | Read the new public IP | *to fill* | New IP; add it to the log in `docs/infrastructure/ec2.md` |
| 4 | Update the DNS record for the domain | *to fill* | Name resolves to the new IP |
| 5 | Check everything | `scripts/status.sh` | Instance OK, volume attached, bucket versioned |
| 6 | Check the stack | `ssh … 'docker compose ps'` | `proxy`, `api`, `db` healthy |
| 7 | Check the endpoint | `curl -sS https://<domain>/health` | `200` |

## End of a lab session

1. Commit and push any evidence or script changes.
2. Stop the instance (the lab also stops it when the session ends).
3. Note the remaining credit.

## Common failures

| Symptom | Likely cause | Diagnose | Fix |
|---|---|---|---|
| `curl` to the domain times out | New public IP after restart, DNS not updated | `dig +short <domain>` vs the instance IP | Update DNS |
| Caddy cannot get a certificate | DNS not pointing at the instance yet, port 80/443 closed, rate limit | `docker compose logs proxy` | Fix DNS or SG; keep the `caddy_data` volume so certificates survive recreation |
| `api` unhealthy | Database not ready or wrong `DATABASE_URL` | `docker compose logs api`, `docker inspect --format '{{json .State.Health}}' <container>` | Fix `.env`, `docker compose up -d` |
| `db` will not start: directory not empty | PostgreSQL data dir points at the volume root that contains `lost+found` | `docker compose logs db` | Use the `/data/postgres` subdirectory |
| Schema changes not applied | Init scripts run only on an empty data directory | `docker compose exec db psql … -c '\dt'` | Apply a migration; never wipe EC2 data to re-run init |
| `/data` missing after reboot | Volume not in `/etc/fstab` or attached to another device name | `lsblk`, `findmnt /data` | Mount by UUID with `nofail` |
| AWS CLI says the token expired | Learner Lab credentials expire with the session | `aws sts get-caller-identity` | Copy fresh credentials from *AWS Details* |
| Presigned URL returns 403 | Expired, or signed with credentials that have since expired | Check `X-Amz-Expires` and time | Generate a new link just before use |

*to fill: add every real incident here with the date it happened.*
