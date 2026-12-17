# tests/ · Smoke and API tests

**Owner:** Soha Hossam Eldin · **Issues:** B-06, CORE-06, APP-02c

| Folder | Content | Runs against |
|---|---|---|
| `smoke/` | Fast shell checks, e.g. `checkpoint.sh`: health, create a run, read it back | Local stack or EC2 |
| `api/` | pytest suite for both workflows and the permission rules | Local stack or EC2 |

Unit tests for individual modules live next to the code in `app/tests/`.

## Running

Every test reads the target from `BASE_URL`, so the same suite verifies the laptop and the deployment:

```bash
BASE_URL=http://localhost:8000 ./tests/smoke/checkpoint.sh
BASE_URL=https://<domain> pytest tests/api
```

Tokens for the demo users come from environment variables (`LEAD_TOKEN`, `MEMBER_TOKEN`), never from files in Git.

Results are recorded in the [test matrix](../docs/testing/test-matrix.md) with the date and an evidence link.
