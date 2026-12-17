# app/ · FastAPI service

The API that records artifact versions and runs, talks to S3 with the instance role, and serves the leaderboard. The contract it implements is [docs/architecture/api-contract.md](../docs/architecture/api-contract.md).

## Planned layout

```text
app/
├── Dockerfile                 Arsany      B-04 (single-stage) → CORE-04 (multi-stage, non-root)
├── .dockerignore              Arsany      B-04
├── requirements.txt           Ahmed       B-01 (pinned versions)
├── src/locker/
│   ├── main.py                Ahmed       B-01  app, routers, GET /health
│   ├── config.py              Ahmed       B-01  settings from environment variables only
│   ├── db.py                  Ahmed       B-01  connection pool / session
│   ├── auth.py                Muhammed    APP-00  bearer token → user, require_role("lead")
│   ├── routers/
│   │   ├── runs.py            Ahmed       B-01, APP-02a
│   │   ├── artifacts.py       Arsany      APP-01b
│   │   └── leaderboard.py     Mostafa     APP-02b  leaderboard + releases
│   └── services/
│       └── storage.py         Muhammed    APP-01a  presign, head, copy (boto3)
└── tests/                     Everyone, extended by Soha
```

The build context for the image is `app/`, so `.dockerignore` lives here. SQL schema and seed files live in [`db/init/`](../db/README.md).

## Run and test locally

```bash
cd app
pip install -r requirements-dev.txt
# API (needs a PostgreSQL built from db/init/*.sql)
DATABASE_URL=postgresql://locker:change-me@localhost:5432/locker PYTHONPATH=src \
  uvicorn locker.main:app --host 0.0.0.0 --port 8000
# Tests create and drop their own throw-away database; any role allowed to CREATE DATABASE works
TEST_ADMIN_URL=postgresql://postgres@localhost:5432/postgres pytest
```

Container start command (B-04): `uvicorn locker.main:app --host 0.0.0.0 --port 8000` with `PYTHONPATH=/app/src` (or `pip install` the package). Variables: `DATABASE_URL` (required), `LOG_LEVEL` (optional).

## Rules

- Configuration comes **only** from environment variables (see the contract's configuration table). No credentials in code.
- boto3 uses the default credential chain: the instance profile on EC2, the Learner Lab credentials file locally. Never pass access keys.
- Request and response bodies are Pydantic models, so the OpenAPI docs at `/docs` stay accurate.
- Each router ships with tests for its success path and its main error paths.
- Change the contract first, then the code, in the same PR.
