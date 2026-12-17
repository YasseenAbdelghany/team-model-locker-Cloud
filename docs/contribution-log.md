# Contribution log

The brief requires an individual contribution log (member, task, date, commit or evidence) alongside the repository history. Add a row for every merged PR or piece of evidence you produce. Soha checks it before each milestone.

| Member | Task | Date | Commit or evidence link |
|---|---|---|---|
| Yasseen Ahmed ElSayed | Repository setup: structure, README, project plan, templates and the 29-issue backlog | 2026-12-17 | [44b7ac7](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/commit/44b7ac7) · [issues](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues) |
| Ahmed Khaled Ahmed | B-01 (#3): schema, synthetic seed, `GET /health`, `POST /runs`, `GET /runs/{id}`, tests, contract v1.0 | 2026-12-17 | PR for `feat/3-runs-api` · [evidence](evidence/milestone-b/2026-12-17_runs-vertical-slice_ahmed.txt) |
| Arsany Refaat Fathy | B-04: initial Dockerfile, api+db Compose stack, `.env.example`, README local startup, baseline image measurements, local Compose evidence (T2) | 2026-12-17 | [PR #30](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/30) · [docker-build.md](decisions/measurements/docker-build.md) · [compose-integration.md](evidence/milestone-b/compose-integration.md) |
| Ahmed Khaled Ahmed | APP-02a (#20): authenticated runs, committed-only rule, metric validation, `GET /runs` paging, indexes, trace query | 2026-12-17 | PR for `feat/20-runs-validation` · `db/queries/trace.sql` |
| Ahmed Khaled Ahmed | CORE-01 (#9): as-deployed diagram, workflow traces, ADR-001…003 with a measured image-build comparison, report §1, §2, §4 drafts | 2026-12-17 | PR for `docs/9-architecture-decisions` · [measurement](decisions/measurements/2026-12-17_adr-003-image-build_ahmed.txt) |
| Yasseen Ahmed ElSayed | B-02 (#4): VPC, subnets, routes, IGW, S3 endpoint, security group, EC2 with IMDSv2 and LabInstanceProfile, bootstrap; network.md, ec2.md | 2026-12-17 | [infra/network](../infra/network) · [evidence](evidence/milestone-b/) |
| Yasseen Ahmed ElSayed | APP-00, APP-01a/b, APP-02b (#15 #17 #18 #21): users and tokens, S3 artifact lifecycle, leaderboard and releases, 55 tests | 2026-12-17 | [PR #36](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/36) |
| Yasseen Ahmed ElSayed | CORE-04, CORE-03, CORE-05 scripts (#12 #11 #13): multi-stage non-root image, Caddy, internal network, deploy, S3/EBS/snapshot and ops scripts | 2026-12-17 | [PR #37](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/37) |
| Yasseen Ahmed ElSayed | AWS deployment and T1–T8 evidence; IAM matrix, storage design, runbook, cost, cleanup, risks, README, report §3, §5, §6 | 2026-12-17 | [PR #40](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/40) · [PR #41](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/41) · [test matrix](testing/test-matrix.md) |
| Arsany Refaat Fathy | CORE-04 (#12), local part: multi-stage non-root image, Caddy and internal network drafted in PR #35 (the version on `main` is PR #37 by Yasseen); merged stack verified locally, image measurements, T3 and T8 local rehearsals, README startup commands. The EC2 deployment and the graded T1–T8 runs are Yasseen's (PRs #40, #41) | 2026-12-17 | [PR #35](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/pull/35) · [docker-build.md](decisions/measurements/docker-build.md) · [checks](evidence/T2/2026-12-17_merged-stack-checks-local_arsany.txt) |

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
