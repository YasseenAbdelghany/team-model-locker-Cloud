# Ahmed Khaled Ahmed · Solution architect / researcher

| | |
|---|---|
| **GitHub** | [@ahklsfg](https://github.com/ahklsfg) |
| **You own** | The application's data model and runs API, the architecture, and the three design decisions |
| **Rubric you carry** | Problem definition, architecture and research (**3 marks**) + the vertical slice every other part builds on |
| **Your issues** | [#3 B-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/3) · [#9 CORE-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/9) · [#20 APP-02a](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/20) · parent [#2](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/2), [#19](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/19) |

## Your mission

You write the **first working code** in the project: the FastAPI app, the PostgreSQL schema and the run endpoints. Four people build on top of it, so it must land on `main` early, during Block A of Day 1. After that you become the team's **architect**: you draw what was really deployed, write three design-decision records, and prove a score can be traced to exact S3 file versions.

## Dependencies

| You need | From | When |
|---|---|---|
| Agreement on version IDs (15-minute talk) | Muhammed | Kickoff |
| `compose.yaml` to run PostgreSQL with the app | Arsany | End of Block A (use a temporary `docker run` PostgreSQL until then) |
| `auth.py` for `created_by` | Muhammed | Block B |
| Image size and build time, before and after | Arsany | End of Day 1, for ADR-003 |
| Network test results | Yasseen | Day 2, for ADR-002 |

| Others need from you | Who | When |
|---|---|---|
| App skeleton + schema + start command merged to `main` | Arsany, Mostafa, Muhammed, Soha | **Middle of Block A** (critical) |
| API contract confirmed (v1.0) | Everyone | Kickoff |
| Trace query (run → exact S3 versions) | Soha, report | Day 2 |
| Report sections §1, §2, §4 | Soha | Day 2 write-up |

## Day 1

### Kickoff (30 min)
- [ ] Open [api-contract.md](../architecture/api-contract.md) with Muhammed and Arsany. Confirm the tables, the endpoints and the version IDs, or change them now. Set the status to **v1.0**.
- [ ] Agree with Arsany on the folder layout in [app/README.md](../../app/README.md) and the start command `uvicorn locker.main:app --host 0.0.0.0 --port 8000`.

### Block A: the vertical slice ([#3](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/3))
- [ ] Branch `feat/3-runs-api`.
- [ ] Temporary local database until Arsany's Compose file lands:
  ```bash
  docker run -d --name pg-dev -e POSTGRES_USER=locker -e POSTGRES_PASSWORD=devpass \
    -e POSTGRES_DB=locker -p 5432:5432 postgres:16-alpine
  ```
- [ ] `db/init/001_schema.sql`: `users`, `artifacts`, `artifact_versions`, `runs`, `run_metrics`, `releases`, with the constraints listed in the contract.
- [ ] `db/init/002_seed.sql`: one dataset version (`1111…`) and one checkpoint version (`2222…`), both `committed`, S3 fields `SIMULATED-…`.
- [ ] `app/src/locker/config.py`: read `DATABASE_URL` and the others from the environment only.
- [ ] `app/src/locker/main.py`: `GET /health` runs `SELECT 1`, returns `200 {"status":"ok"}` or `503`.
- [ ] `routers/runs.py`: `POST /runs` and `GET /runs/{id}` with these rules:

  | Case | Response |
  |---|---|
  | Valid run on two committed versions of the right kind | `201` + stored run |
  | Unknown version ID | `404` |
  | Version pending or failed, or dataset/checkpoint mixed up | `409` |
  | Bad body (missing field, metric not a number) | `422` |

- [ ] `app/requirements.txt` with pinned versions (for example `fastapi`, `uvicorn[standard]`, `psycopg[binary]`, `pydantic`, `boto3`, `pytest`, `httpx`).
- [ ] Tests in `app/tests/test_runs.py` for the four cases.
- [ ] **Open the PR and merge it into `main` as soon as it works.** Post in the team chat: "app skeleton is on main".

### Block B: harden runs ([#20](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/20)) and start research
- [ ] `created_by` from Muhammed's `get_current_user`.
- [ ] Metric validation: names match `^[a-z][a-z0-9_]{0,31}$`, values are finite numbers, at least one metric.
- [ ] `GET /runs?dataset_version_id=…` and the indexes `runs(dataset_version_id)` and `run_metrics(metric_name, value DESC)`.
- [ ] Copy [adr-template.md](../decisions/adr-template.md) three times and fill in the question, alternatives and criteria for each record (see *Research* below).

## Day 2

- [ ] **AWS session:** follow one run end to end on EC2 with Arsany and Mostafa, and save the trace query result to `docs/evidence/T1/`.
- [ ] Draw the **as-deployed** diagram in draw.io with AWS icons → `docs/architecture/architecture.drawio` + `.png`. Use dashed outlines for anything not deployed.
- [ ] Finish the three ADRs with sources and measured evidence.
- [ ] Write report §1 Introduction, §2 Architecture (with Yasseen) and §4 Research in `docs/report/`.

## Research: the three decision records

| Record | Question | Alternatives | Evidence to use |
|---|---|---|---|
| ADR-001 | Where do artifact bytes and run records live? | S3 · EBS files · PostgreSQL BLOBs | S3 versioning, presigned sharing, durability vs cost table (estimated) |
| ADR-002 | Where do services sit in the network? | One EC2 in the public subnet (chosen) · DB on a private EC2 · managed RDS | Yasseen's T6 tests (measured); what the private subnet adds without NAT |
| ADR-003 | How is the API image built? | Single-stage root · multi-stage non-root · Alpine base | Arsany's size and build time numbers (**measured**) |

Each record: one page, at least one official source, every evidence row labelled *measured*, *estimated* or *opinion*, and a *Limitations* paragraph.

## The trace query (your proof of reproducibility)

```sql
SELECT r.id, r.name, m.value AS f1,
       dv.version_number AS dataset_v, dv.s3_version_id AS dataset_s3_version,
       cv.version_number AS checkpoint_v, cv.s3_version_id AS checkpoint_s3_version
FROM runs r
JOIN run_metrics m       ON m.run_id = r.id AND m.metric_name = 'f1'
JOIN artifact_versions dv ON dv.id = r.dataset_version_id
JOIN artifact_versions cv ON cv.id = r.checkpoint_version_id
WHERE r.id = '<run-id>';
```

## Done when

- [ ] `POST /runs` + `GET /runs/{id}` work in the Compose stack, locally and on EC2.
- [ ] Contract is v1.0 and matches the code.
- [ ] Three ADRs, the as-deployed diagram, and report §1, §2, §4 are in the repo.
- [ ] The trace query output is saved as evidence.
- [ ] Issues #3, #9 and #20 are ticked and closed; contribution-log rows added.

## Your part in the demo

Part 1, **problem and architecture** (about 2 minutes): the problem, the two workflows, the diagram, and one design decision with its measurement.

## Questions you must be able to answer

- Why S3 for files but PostgreSQL on EBS for records?
- Why is the whole stack in the public subnet, and what is the private subnet for?
- How do you know which exact checkpoint and dataset produced F1 = 0.91?
- What would you change at 100 teams instead of one?
