# db/ · PostgreSQL schema and seed

**Owner:** Ahmed Khaled Ahmed · **Issues:** B-01, APP-02a

```text
db/init/
├── 001_schema.sql    tables, constraints, indexes (see the data model in the contract)
├── 002_seed.sql      synthetic seed: two committed versions with fixed IDs
└── 003_runs_indexes.sql   APP-02a indexes, idempotent (IF NOT EXISTS)
db/queries/
└── trace.sql         run or release → exact dataset and checkpoint S3 VersionIds (CORE-01)
```

### Applying a later file on EC2 (no data loss)

```bash
docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" < db/init/003_runs_indexes.sql
```

Every file after `002` must be idempotent (`IF NOT EXISTS`, guarded `ALTER`), so it is safe both on a fresh volume and on the existing EBS data.

### Trace a run to its exact S3 versions

```bash
docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -v run_id="'<run uuid>'" -v release_id=NULL < db/queries/trace.sql
```

Compose mounts `db/init/` read-only at `/docker-entrypoint-initdb.d`. Files run in name order.

## Things to know

- **Init scripts run only when the data directory is empty**, that is on the very first start. Changing `001_schema.sql` later does nothing to an existing database.
  - Locally you may reset with `docker compose down -v`, which **destroys local data**.
  - On EC2 the data lives on EBS and must never be wiped to re-run init. Add a numbered migration file and apply it with `psql` instead, and record it in the PR.
- Seed data is synthetic. Seeded S3 fields are placeholders (`SIMULATED-…`) until Workflow 1 is wired to S3.
- Demo user tokens are never written in SQL. They come from `.env` and are stored hashed.
