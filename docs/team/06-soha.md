# Soha Hossam Eldin · Testing and documentation

| | |
|---|---|
| **GitHub** | [@Sohahossam](https://github.com/Sohahossam) |
| **You own** | The test matrix T1–T8, automated tests, the README, the technical report, the contribution log, the demo plan and the Canvas submission |
| **Rubric you carry** | Testing, reproducibility and technical documentation (**2 marks**), and the quality of everything graders read |
| **Brief requirements** | All tests **T1–T8**, the Milestone C deliverables list |
| **Your issues** | [#8 B-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/8) · [#14 CORE-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/14) · [#22 APP-02c](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/22) · parent [#2](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/2), [#19](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/19) · bonus [#29](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/29) |

## Your mission

You are the team's **quality gate and integrator**. You prove every feature works with repeatable tests, record each of T1–T8 exactly as the brief requires, make sure a stranger can run the project from the README, collect everyone's evidence and report sections into one 5–10 page report, and submit. A feature counts only if it is evidenced, and that is your call.

## Dependencies

| You need | From | When |
|---|---|---|
| Running local stack (`compose.yaml`) | Arsany | End of Block A |
| `POST/GET /runs` | Ahmed | Middle of Block A |
| Leaderboard + releases | Mostafa | End of Day 1 |
| Demo tokens (`lead-demo`, `member-demo`) | Muhammed | Block B |
| Evidence files for T1–T8 | Everyone (see the table below) | Day 2 AWS session |
| Report sections | Every lead | Day 2 write-up |

| Others need from you | Who | When |
|---|---|---|
| Smoke test that proves the vertical slice | Everyone (Milestone B) | End of Day 1 |
| Test results and gaps (what is still failing) | The owner of each failing part | As soon as found |
| Final report, README, submission | The whole team / graders | End of Day 2 |

## Day 1

### Kickoff
- [ ] Take notes of every decision (contract v1.0, deployment account, DNS name) and post them in the team chat.
- [ ] Open [test-matrix.md](../testing/test-matrix.md) and [contribution-log.md](../contribution-log.md); they are yours to keep complete.

### Block A: smoke test + README ([#8](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/8))
- [ ] **`tests/smoke/checkpoint.sh`**: reads `BASE_URL`, fails loudly on any mismatch:
  ```bash
  #!/usr/bin/env bash
  # checkpoint.sh: health → create a run on the seeded versions → read it back → compare.
  # Usage: BASE_URL=http://localhost:8000 ./tests/smoke/checkpoint.sh   (exit 0 pass, 1 fail)
  set -euo pipefail
  BASE_URL=${BASE_URL:-http://localhost:8000}
  # 1. curl -fsS "$BASE_URL/health"
  # 2. POST /runs with dataset 1111… and checkpoint 2222…, metrics {"f1":0.91}; extract "id" with python -c
  # 3. GET /runs/$ID and check the name and f1 match; print PASS or FAIL with the reason
  ```
- [ ] Fill the README *Local startup* section with Arsany's exact commands.

### Block B: reproduce + workflow tests
- [ ] **Fresh-clone check:** in a new folder, follow only the README: clone, `.env`, `docker compose up -d --build`, run `checkpoint.sh`. Fix the README for every step that was unclear. Note how long it took.
- [ ] **Milestone B evidence pack** in `docs/evidence/milestone-b/`: smoke output, `psql` row, Yasseen's VPC/EC2 outputs, Muhammed's S3/LabRole outputs, Mostafa's `status.sh` and risk register. Add a short `README.md` listing them.
- [ ] **Workflow tests** ([#22](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/22)) in `tests/api/test_workflow2.py` (pytest + httpx), reading `BASE_URL`, `LEAD_TOKEN`, `MEMBER_TOKEN` from the environment:

  | Test | Expected |
  |---|---|
  | No token / wrong token | `401` |
  | Run on a pending or failed version | `409`, nothing stored |
  | v2 run with the highest F1 | absent from the v1 leaderboard |
  | Member calls `POST /releases` | `403`, release list unchanged |
  | Lead promotes the top v1 run | `201`, release has the run's exact checkpoint version |

- [ ] Run a 10-minute **checkpoint rehearsal** with everyone at the end of Day 1.

## Day 2

### AWS session: record every test live
Sit with each owner while they run their test and fill the matrix immediately: goal, steps, expected, actual, pass/fail, **date**, evidence link.

| Test | Run by | Evidence folder |
|---|---|---|
| T1 Reachability (workflow through `https://<domain>`) | Arsany, Ahmed, Yasseen | `T1/` |
| T2 Container cooperation | Arsany | `T2/` |
| T3 Persistence (recreate + stop/start) | Muhammed, Arsany | `T3/` |
| T4 S3 versions + controlled access | Muhammed | `T4/` |
| T5 Snapshot restore | Muhammed | `T5/` |
| T6 Network + IAM (1 allowed, 2+ blocked) | Yasseen, Muhammed | `T6/` |
| T7 CLI + scripts | Mostafa | `T7/` |
| T8 Failure → diagnosis → recovery | Arsany, Mostafa | `T8/` |

- [ ] Run your own suites against EC2: `BASE_URL=https://<domain> ./tests/smoke/checkpoint.sh` and `pytest tests/api`.

### Write-up and submission ([#14](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/14))
- [ ] **README final:** prerequisites, local startup, AWS deployment (from Arsany), testing, troubleshooting (from Mostafa's runbook), teardown. Remove every 🚧 marker. Re-run the commands yourself.
- [ ] **Report** (5–10 pages, structure in [report/README.md](../report/README.md)): collect §1, §2, §4 from Ahmed, §3 from Yasseen, Muhammed, Arsany and Mostafa, §6 from Mostafa; you write §5 Verification and recovery. Add the cover, the contribution table, references and the **AI-assistance declaration**. Export to PDF.
- [ ] **Contribution log:** every member has rows with commit links.
- [ ] **Final checklist** against the brief: source + dependencies · Dockerfile, `compose.yaml`, `.dockerignore`, `.env.example` · README · diagram · evidence, scripts, logs, backup/restore · report · tests, cost, references, contribution table, AI declaration.
- [ ] **Secret scan:** `git log -p | grep -inE "password=|secret|token=|AKIA|X-Amz-Signature"` returns nothing real.
- [ ] Tag the commit you submit: `git tag v1.0-final && git push origin v1.0-final`. Submit **one** repository link on Canvas.
- [ ] **Rehearse the demo twice** with a timer (12–15 minutes):

  | Part | Content | Presenter |
  |---|---|---|
  | 1 | Problem and architecture | Ahmed |
  | 2 | Live workflow on EC2 | Arsany, Mostafa |
  | 3 | AWS deployment and security | Yasseen, Muhammed |
  | 4 | Docker and storage | Arsany, Muhammed |
  | 5 | Validation, research, limitations | Soha, Ahmed, Mostafa |

  Prepare a fallback: if the lab or DNS fails during the demo, show the recorded evidence.

## Done when

- [ ] T1–T8 all recorded with every field and an evidence link.
- [ ] Someone who did not write it can deploy from the README.
- [ ] Report is 5–10 pages with every required element, exported to PDF.
- [ ] Contribution log complete; repository tagged and submitted on Canvas.
- [ ] Two timed rehearsals done with all six members.
- [ ] Issues #8, #14, #22 closed.

## Your part in the demo

Part 5, **validation**: the test matrix, one automated test run live, what passed, what was limited by the lab, and how each limitation was handled.

## Questions you must be able to answer

- How do you know the system still works after a container is recreated?
- Which test proves the database is not reachable from the internet, and what did it show?
- How would a new teammate start the project from zero, and how long does it take?
- Which tests were affected by Learner Lab limits, and what did you do instead?
