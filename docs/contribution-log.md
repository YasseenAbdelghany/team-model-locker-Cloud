# Contribution log

The brief requires an individual contribution log (member, task, date, commit or evidence) alongside the repository history. Add a row for every merged PR or piece of evidence you produce. Soha checks it before each milestone.

| Member | Task | Date | Commit or evidence link |
|---|---|---|---|
| Yasseen Ahmed ElSayed | Repository setup: structure, README, project plan, templates and the 29-issue backlog | 2026-12-17 | [44b7ac7](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/commit/44b7ac7) · [issues](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues) |
| Ahmed Khaled Ahmed | B-01 (#3): schema, synthetic seed, `GET /health`, `POST /runs`, `GET /runs/{id}`, tests, contract v1.0 | 2026-12-17 | PR for `feat/3-runs-api` · [evidence](evidence/milestone-b/2026-12-17_runs-vertical-slice_ahmed.txt) |
| Arsany Refaat Fathy | B-04: initial Dockerfile, api+db Compose stack, `.env.example`, README local startup, baseline image measurements, local Compose evidence (T2) | 2026-12-17 | [PR #30](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/30) · [docker-build.md](decisions/measurements/docker-build.md) · [compose-integration.md](evidence/milestone-b/compose-integration.md) |
| Ahmed Khaled Ahmed | APP-02a (#20): authenticated runs, committed-only rule, metric validation, `GET /runs` paging, indexes, trace query | 2026-12-17 | PR for `feat/20-runs-validation` · `db/queries/trace.sql` |
| Ahmed Khaled Ahmed | CORE-01 (#9): as-deployed diagram, workflow traces, ADR-001…003 with a measured image-build comparison, report §1, §2, §4 drafts | 2026-12-17 | PR for `docs/9-architecture-decisions` · [measurement](decisions/measurements/2026-12-17_adr-003-image-build_ahmed.txt) |
| Arsany Refaat Fathy | CORE-04 (#12), local part: multi-stage non-root image, Caddy and internal network drafted in PR #35 (the version on `main` is PR #37 by Yasseen); merged stack verified locally, image measurements, T3 and T8 local rehearsals, README startup commands. EC2 deployment **not done** | 2026-12-17 | [PR #35](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/35) · [docker-build.md](decisions/measurements/docker-build.md) · [checks](evidence/T2/2026-12-17_merged-stack-checks-local_arsany.txt) |

## Summary by member

Filled in by Soha for the final report.

| Member | Lead area | Main contributions | Commits |
|---|---|---|---|
| Ahmed Khaled Ahmed | Solution architect / researcher | | |
| Yasseen Ahmed ElSayed | AWS compute and networking | | |
| Muhammed Adel Abdulrahman | Identity and storage | | |
| Arsany Refaat Fathy | Docker and deployment | | |
| Mostafa Mohamed Ahmed | Automation and cost | | |
| Soha Hossam Eldin | Testing and documentation | | |
