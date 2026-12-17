# Contributing to Team Model Locker

This is how the six of us work in this repository. The rules exist for two reasons: the stack has to be rebuildable from Git after any Learner Lab reset, and the commit history is part of everyone's individual assessment.

## 1. Pick up work

1. Open the [issues](https://github.com/YasseenAbdelghany/team-model-locker-Cloud/issues) and filter by your name (`assignee:@me`) and the current milestone.
2. Read the whole issue: **Depends on**, **Tasks**, **Acceptance criteria** and **Evidence**. If something is unclear, ask in the issue, not in private chat, so the answer stays with the task.
3. Comment when you start, when you are blocked (add the `status: blocked` label and mention who you are waiting for) and when you hand something over.

New work that is not in an issue yet: open one with the **Task** template first.

## 2. Branches

`main` always works. Nobody pushes to it directly; everything arrives through a pull request.

Branch from an up-to-date `main` and name the branch `<type>/<issue-number>-<short-slug>`:

| Type | Use for | Example |
|---|---|---|
| `feat` | Application features | `feat/14-runs-endpoints` |
| `infra` | AWS resources, bootstrap, network, storage | `infra/9-vpc-and-sg` |
| `docker` | Dockerfile, Compose, Caddy | `docker/11-compose-stack` |
| `ops` | Scripts, monitoring, cost, cleanup | `ops/12-status-script` |
| `test` | Tests and test evidence | `test/13-smoke-checks` |
| `docs` | Documentation, report, diagrams | `docs/16-adr-storage` |
| `fix` | Bug fixes | `fix/31-healthcheck-timeout` |

```bash
git switch main && git pull
git switch -c feat/14-runs-endpoints
```

## 3. Commits

Use [Conventional Commits](https://www.conventionalcommits.org/) and reference the issue:

```text
feat(api): add POST /runs with version checks (#14)
infra(network): add private route table without IGW route (#9)
docs(adr): record EBS vs S3 decision (#16)
```

- **Commit your own work under your own identity.** Your `git config user.email` must be an email verified on your GitHub account, or the commit will not count as yours.
- Paired on something? Add a trailer so both people get credit:
  `Co-authored-by: Name <email@example.com>`
- Small, focused commits beat one huge commit at the end.

## 4. Pull requests

1. Push the branch and open a PR. The template asks for the linked issue (`Closes #14`), what you tested and the evidence you added.
2. Request **one reviewer from another lead area**. Reviewing someone else's work is how everyone prepares for cross-area questions in the oral defence.
3. Reviewers check behaviour, not just style: run the commands in "How I tested" when possible.
4. Merge with **Squash and merge** once approved and green. The squash title follows the commit convention.
5. Delete the branch after merging.

## 5. Definition of Done

An issue is closed only when all of these are true:

- [ ] The acceptance criteria in the issue are met and ticked.
- [ ] Code, scripts and configuration are merged into `main`. No step lives only on someone's laptop or on the EC2 instance.
- [ ] Docs are updated wherever commands or behaviour changed (README, runbook, contract).
- [ ] Evidence is saved under `docs/evidence/<test-id>/` and is sanitized (see below).
- [ ] The matching row in [docs/testing/test-matrix.md](docs/testing/test-matrix.md) is updated, if the issue feeds a test.
- [ ] You added a row to [docs/contribution-log.md](docs/contribution-log.md).

## 6. Secrets and data: hard rules

Never commit any of the following. Reviewers reject the PR, and a leaked secret must be rotated immediately.

- `.env` files, passwords, database credentials
- AWS credentials of any kind, including temporary Learner Lab credentials from *AWS Details*
- Private keys (`*.pem`, `vockey`, `id_ed25519`)
- Live presigned URLs (redact the `X-Amz-Signature` and `X-Amz-Credential` query values)
- API or MCP bearer tokens, LLM API keys
- Real or personal data. **Synthetic data only.**

Configuration goes in environment variables. `.env.example` documents every variable with a placeholder value.

## 7. Evidence

The brief says screenshots alone do not prove functional integration. Prefer **text output** captured with the exact command:

```bash
aws ec2 describe-instances --filters Name=tag:Project,Values=team-model-locker \
  --query 'Reservations[].Instances[].{id:InstanceId,state:State.Name}' \
  --output table | tee docs/evidence/T7/2026-12-20_describe-instances_mostafa.txt
```

File names: `YYYY-MM-DD_<what>_<member>.<ext>`, saved under the test they prove (`T1` … `T8`) or `milestone-b/`. Details in [docs/evidence/README.md](docs/evidence/README.md).

## 8. Working in the shared AWS environment

- The team deploys into **one** Learner Lab account (see [project plan](docs/project-plan.md#shared-aws-environment)). Never share Learner Lab logins or the `vockey` private key. Each member gets SSH access with their **own** key.
- Every console action must also exist as a command or a documented step in `infra/` or `scripts/`, so the environment can be rebuilt after a lab reset.
- Tag every resource with `Project=team-model-locker` and `Owner=<your-first-name>`.
- Do not create chargeable resources (NAT Gateway, Elastic IP, load balancer, larger instances) without instructor approval.
- A blocked lab action is not a failure: capture the error, record it in the risk register and ask for an approved alternative.

## 9. Code style

| Language | Rules |
|---|---|
| Python | Python 3.12, type hints, Pydantic models for request and response bodies, `pytest` tests beside the feature. Format with `ruff format` and lint with `ruff check` if you have it installed. |
| Bash | `#!/usr/bin/env bash`, `set -euo pipefail`, a `--help` text, quoted variables, clear exit codes. Run `shellcheck` if available. |
| SQL | Lowercase snake_case names, explicit constraints, one migration file per change. |
| YAML / Compose | Two-space indentation, pinned image tags (no `latest`). |
| Markdown | One sentence per idea, tables for comparisons, relative links inside the repo. |
