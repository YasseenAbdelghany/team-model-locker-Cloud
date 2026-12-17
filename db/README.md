# db/ · PostgreSQL schema and seed

**Owner:** Ahmed Khaled Ahmed · **Issues:** B-01, APP-02a

```text
db/init/
├── 001_schema.sql    tables, constraints, indexes (see the data model in the contract)
└── 002_seed.sql      synthetic seed: two committed versions with fixed IDs, demo users
```

Compose mounts `db/init/` read-only at `/docker-entrypoint-initdb.d`. Files run in name order.

## Things to know

- **Init scripts run only when the data directory is empty**, that is on the very first start. Changing `001_schema.sql` later does nothing to an existing database.
  - Locally you may reset with `docker compose down -v`, which **destroys local data**.
  - On EC2 the data lives on EBS and must never be wiped to re-run init. Add a numbered migration file and apply it with `psql` instead, and record it in the PR.
- Seed data is synthetic. Seeded S3 fields are placeholders (`SIMULATED-…`) until Workflow 1 is wired to S3.
- Demo user tokens are never written in SQL. They come from `.env` and are stored hashed.
