# Project plan

This plan turns the CSE363 brief and our approved Milestone A proposal into work that six people can do in parallel. Every row here maps to a [GitHub issue](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues) with an owner, tasks, acceptance criteria and evidence. If this file and an issue disagree, the issue is the current truth; fix this file in the same PR.

**Contents:** [Timeline](#timeline) · [Ownership](#ownership) · [Milestone B](#milestone-b--technical-checkpoint-week-13) · [Milestone C](#milestone-c--final-submission-week-14) · [Bonus](#bonus--ai-agent-and-mcp-optional) · [Dependencies](#dependencies) · [Rubric map](#rubric-map-20-marks) · [Tests and evidence](#tests-and-evidence) · [Shared AWS environment](#shared-aws-environment) · [Conventions](#conventions) · [Cadence](#cadence)

## Timeline

| Week | Milestone | Outcome |
|---|---|---|
| 11 | **A** · Proposal | ✅ Submitted: problem, workflows, architecture, cost and risk, roles |
| 12–13 | **B** · Technical checkpoint | Local Compose vertical slice (create a run, read it back), initial Dockerfile and Compose file, EC2/VPC evidence, risks and lab restrictions |
| 13–14 | **C** · Final submission | Both workflows on EC2 over HTTPS, T1–T8 evidenced, three design decisions, report, README, Canvas submission, 12–15 minute live demo |
| After core | **Bonus** | Remote MCP server, in-app agent, Claude and Codex clients. Never at the expense of the core. |

Milestones A and B are required checkpoints and are not graded separately. Milestone C carries the 20 marks.

## Ownership

**L** = leads and is accountable · **C** = contributes · blank = kept informed

| Area | Ahmed | Yasseen | Muhammed | Arsany | Mostafa | Soha |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Architecture, research, design decisions | **L** | C | C | C | C | |
| EC2, VPC, subnets, routes, security groups (R1, R2) | | **L** | C | C | | |
| IAM, S3, EBS, backup and recovery (R3–R5) | | C | **L** | C | | |
| Dockerfile, Compose, Caddy, deployment (R6) | C | C | | **L** | | |
| AWS CLI, monitoring, cost, cleanup (R7, R8) | | | C | C | **L** | C |
| Tests T1–T8, README, report, submission | C | C | C | C | C | **L** |
| Workflow 1 · artifacts (APP-01) | | | **L** | **L** | | C |
| Workflow 2 · runs, leaderboard, release (APP-02) | **L** | | | | **L** | C |
| App identity: users, roles, tokens (APP-00) | C | | **L** | | C | |
| Bonus · MCP and agent | **L** | C | C | C | C | C |

## Milestone B · Technical checkpoint (Week 13)

**What we demonstrate.** Start FastAPI and PostgreSQL locally with Compose. Record a run that references two seeded, synthetic version records, then retrieve it by ID. Show the request, the response and the saved row. Explain which storage steps are still simulated. Separately, show EC2 and VPC setup evidence, the initial Dockerfile and Compose file, and a list of risks and lab restrictions.

| Issue | Owner | First handoff |
|---|---|---|
| [ONBOARD](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/1) | Everyone | Repo access, Git identity, tools installed, SSH public key and IP sent to Yasseen |
| [B-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/3) | Ahmed | Agree the data model, seed two version records, implement `POST /runs` and `GET /runs/{id}` |
| [B-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/4) | Yasseen | VPC diagram, routing and security group evidence, EC2 host details for deployment |
| [B-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/5) | Muhammed | Agree artifact version identifiers with Ahmed, verify LabRole, prove private versioned S3 |
| [B-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/6) | Arsany | Package the API and database, share the local startup and health-check commands |
| [B-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/7) | Mostafa | A repeatable status check and a register of remaining operational risks |
| [B-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/8) | Soha | Reproduce the demo from a fresh clone, save results, start the test matrix and contribution log |

**Critical path:** B-01 and B-04 must meet early. Agree the folder layout and the start command on day one, then develop in parallel and integrate. B-02, B-03 and B-05 run independently. B-06 closes the milestone.

## Milestone C · Final submission (Week 14)

| Issue | Owner | Summary | Requirements |
|---|---|---|---|
| [CORE-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/9) | Ahmed | Deployed architecture diagram, workflow traces, three decision records, integration review | Research (3 marks) |
| [CORE-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/10) | Yasseen | Final VPC and EC2, systemd start at boot, one allowed and two blocked network paths | R1, R2, T6 |
| [CORE-03](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/11) | Muhammed | IAM matrix and denial test, private versioned S3, EBS at `/data`, persistence, snapshot restore | R3, R4, R5, T3–T6 |
| [CORE-04](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/12) | Arsany | Caddy + FastAPI + PostgreSQL 16 on EC2, multi-stage non-root image with a measured comparison | R6, T1–T3, T8 |
| [CORE-05](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/13) | Mostafa | Three or more CLI operations, reusable scripts, reconciliation check, failure drill, cost and cleanup | R7, R8, T7, T8 |
| [CORE-06](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/14) | Soha | Test matrix T1–T8, final README, 5–10 page report, Canvas submission, demo rehearsal | All tests, docs |
| [APP-00](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/15) | Muhammed | Users, member and lead roles, bearer-token authentication | R3 (app level) |
| [APP-01](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/16) | Muhammed, Arsany | Workflow 1: pending → committed uploads, history, 15-minute download link, restore | R5, T4 |
| [APP-02](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/19) | Ahmed, Mostafa, Soha | Workflow 2: runs on committed versions, leaderboard per dataset version, lead-only release | T1 |

APP-01 and APP-02 are tracked as parent issues with one sub-issue per owner (APP-01a/b, APP-02a/b/c).

## Bonus · AI agent and MCP (optional)

Starts only after the core works on EC2 and the instructor has approved it, as stated in the proposal. Worth up to 10 marks; it never compensates for a missing core requirement.

| Issue | Owner | Part | Marks it serves |
|---|---|---|---|
| [BONUS-01a](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/24) | Ahmed | In-app agent that discovers tools from the MCP server and chains calls | Agent behaviour (2) |
| [BONUS-01b](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/25) | Mostafa | Typed, documented MCP tools over the application API, with call logging | MCP design (3) |
| [BONUS-01c](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/26) | Muhammed | Per-user token scoping, input validation, 401 on missing or invalid tokens, lead-only promotion | Security (2) |
| [BONUS-01d](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/27) | Yasseen | Public DNS, HTTPS on 443, restricted SSH, reachability after lab restarts | MCP deployment (3) |
| [BONUS-01e](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/28) | Arsany | MCP container behind Caddy at `/mcp`, verified from Claude and Codex | Portability (2) |
| [BONUS-01f](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues/29) | Soha | Bonus README section, updated diagram, demo video | Docs and video (1) |

## Dependencies

```mermaid
flowchart LR
    ON[ONBOARD] --> B01 & B02 & B03 & B04 & B05
    B01["B-01 runs API"] -. "layout + start command" .- B04["B-04 Compose"]
    B01 & B04 --> B06["B-06 fresh-clone demo"]
    B02["B-02 VPC + EC2"] & B03["B-03 S3 + LabRole"] & B05["B-05 status + risks"] --> B06

    B02 --> C02["CORE-02 network"]
    B03 --> C03["CORE-03 IAM, S3, EBS"]
    B04 --> C04["CORE-04 deploy"]
    C02 --> C04
    C03 --> C04
    B05 --> C05["CORE-05 ops + cost"]

    B01 --> A2a["APP-02a runs"]
    A00["APP-00 auth"] --> A1b & A2b
    C03 --> A1a["APP-01a S3 service"]
    A1a --> A1b["APP-01b artifact API"]
    A2a --> A2b["APP-02b leaderboard + release"]
    A2b --> A2c["APP-02c workflow tests"]
    A1b --> C05

    C04 -->|"measurement"| C01["CORE-01 decisions"]
    C04 & C05 & A1b & A2c & C01 --> C06["CORE-06 submission"]
    C06 -.->|"core done + approval"| BON["BONUS-01"]
```

## Rubric map (20 marks)

| Category | Marks | Lead | What earns the marks |
|---|:-:|---|---|
| Problem definition, architecture and research quality | 3 | Ahmed | Clear problem and users; as-deployed diagram with data flows; three decision records with sources, alternatives and one measurement |
| AWS EC2, VPC/networking and IAM | 4 | Yasseen, Muhammed | Custom VPC with public and private subnets, documented SG rules, IMDSv2, LabRole profile, IAM matrix, allowed and denied tests, one allowed and two blocked paths |
| EBS/S3 integration, persistence, backup and recovery | 4 | Muhammed | Separate EBS volume at `/data` used by PostgreSQL, survives recreation and stop/start, snapshot restored to a new volume, S3 versioning with presigned access |
| Docker engineering, multi-container setup and EC2 deployment | 4 | Arsany | Student-authored multi-stage non-root Dockerfile, three cooperating services, internal network, health checks, restart policy, measured comparison, clean deploy on EC2 |
| AWS CLI, observability, reliability and cost awareness | 2 | Mostafa | Reusable commented scripts across two or more services, status and logs, failure drill, cost table, tested cleanup |
| Testing, reproducibility and technical documentation | 2 | Soha | T1–T8 recorded with all fields, README that works from a fresh clone, 5–10 page report |
| Individual understanding, contribution and oral defence | 1 | Everyone | Own commits, contribution log rows, can answer outside own area |

## Tests and evidence

Soha coordinates the [test matrix](testing/test-matrix.md). Each owner produces the evidence and hands it over.

| Test | Evidence | Produced by, with Soha |
|---|---|---|
| T1 · Reachability | A meaningful workflow completed through the EC2 endpoint | Yasseen, Ahmed, Arsany |
| T2 · Container cooperation | Compose communication, status, logs and health check | Arsany |
| T3 · Persistence | The same saved record before and after container recreation | Muhammed, Arsany |
| T4 · Storage protection | Two S3 versions and controlled retrieval | Muhammed |
| T5 · Recovery | Snapshot and verified restore, or an approved substitute | Muhammed |
| T6 · Security | One allowed and two blocked paths, plus IAM allowed and denied evidence | Yasseen, Muhammed |
| T7 · Automation | AWS CLI outputs and a reusable script run | Mostafa |
| T8 · Operational failure | Failure, diagnosis, recovery and a successful recheck | Arsany, Mostafa |

## Shared AWS environment

Each student has their own AWS Academy Learner Lab account, but the **authorized deployment lives in one account**. Lab accounts cannot create IAM users, so access is organized like this:

| Topic | Agreement |
|---|---|
| Deployment account | One member's Learner Lab hosts the final VPC, EC2, EBS and S3. Proposed: **Yasseen** (compute and networking lead). Confirmed in B-02. |
| Developing in parallel | Everyone rehearses their part in their **own** Learner Lab from the scripts in `infra/` and `scripts/`, then runs it in the deployment account together with the account holder (screen share, the owner drives). |
| SSH access | Each member sends their **public** SSH key and `/32` IP (ONBOARD). Yasseen adds the key to `authorized_keys` and the IP to the security group. Private keys and Learner Lab logins are never shared. |
| Credentials on laptops | Temporary credentials from *AWS Details* go in `~/.aws/credentials` only, expire with the session and are never committed. |
| Session routine | Start lab → start instance → note the new public IP → update DNS and the endpoint log → run `scripts/status.sh` → work → stop the instance. See the [runbook](operations/runbook.md). |
| Spending | Watch the credit shown in the lab each session. No NAT Gateway, Elastic IP, load balancer or larger instance without instructor approval. |
| Lab restrictions | Capture the error, add it to the risk register, propose an alternative and get approval. A diagram is never presented as a deployed resource. |

## Conventions

### Resource names and tags

| Resource | Name |
|---|---|
| VPC | `tml-vpc` |
| Subnets | `tml-public-1a`, `tml-private-1a` |
| Route tables | `tml-public-rt`, `tml-private-rt` |
| Internet Gateway | `tml-igw` |
| S3 gateway endpoint | `tml-s3-endpoint` |
| Security group | `tml-web-sg` |
| EC2 instance | `tml-app` |
| EBS data volume | `tml-data` |
| S3 bucket | `tml-artifacts-<account-id>` |

Every resource carries `Project=team-model-locker` and `Owner=<first-name>`. Scripts find resources by the `Project` tag, so do not skip it.

### Identifiers

Agreed in B-01 and B-03; the [API and data contract](architecture/api-contract.md) is the reference.

- API and database use UUIDs. Each artifact version also has a per-artifact `version_number` (v1, v2, …).
- S3 key per artifact: `artifacts/<kind>/<artifact_id>/<filename>`. The same artifact always uses the same key, so S3 versioning stacks its versions.
- The S3 `VersionId` is stored on every committed version and is what makes a download exact.

### Issue IDs

| Prefix | Meaning |
|---|---|
| `ONBOARD` | Team setup |
| `B-xx` | Milestone B work, one per lead |
| `CORE-xx` | Milestone C core work, one per lead |
| `APP-xx` | Application workflows (sub-issues `a`, `b`, `c` per owner) |
| `BONUS-01x` | Optional AI agent and MCP work |

## Cadence

| When | What |
|---|---|
| Every working day | A short progress comment on the issue you are working on: done, next, blocked |
| Twice a week | 15-minute sync: walk the milestone board, unblock handoffs |
| Before each checkpoint | Full rehearsal from a fresh clone with everyone presenting their part |
| Every merged PR | Contribution log row, test matrix row if relevant |
