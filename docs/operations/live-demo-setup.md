# Live demo setup · before the discussion

Everything to do before a live demonstration so that the core app, the MCP server, the agent, Claude and Codex all work
on the first try. Start **at least 30 minutes before** the discussion. The Learner Lab gives the instance a **new public
IP every session**, so the domain changes and steps B and C are needed every time.

Never show `.env`, a token or the LLM key on screen. Every command below keeps them hidden.

What to show live for each line of the discussion rubric, and who shows it: [discussion-run-sheet.md](discussion-run-sheet.md).

## A · AWS: bring the stack up (≈10 min)

1. **Learner Lab → Start Lab** and wait for the green circle. The session lasts 4 hours; pressing **Start Lab** again
   resets the timer, so press it once more just before the discussion starts.
2. **EC2 → `tml-app` → Instance state → Start.** Wait for **2/2 checks passed** (2–3 minutes).
3. **Connect → Session Manager → Connect**, then:

   ```bash
   sudo su - ec2-user
   cd /opt/team-model-locker && git pull --ff-only
   bash scripts/demo/preflight.sh
   ```

   The stack, the bonus and the new domain start **by themselves** at boot (`model-locker.service`); nothing has to be
   redeployed. `preflight.sh` checks the volume, the containers, `/health`, the 401 on `/mcp`, the host allow-list and
   the demo data, and ends with **READY** and today's URLs. Write the domain down: `<ip-with-dashes>.sslip.io`.

4. If it ends with **NOT READY**, each `FAIL` line says what to run. The two usual ones:

   | FAIL | Do |
   |---|---|
   | `/health -> no answer` right after the start | wait 30 s (Caddy is getting the certificate) and run `preflight.sh` again |
   | `newest sentiment-reviews version has no runs` | `bash scripts/demo/preflight.sh --seed-runs` |

## B · Laptop: point Codex at today's domain (≈3 min)

1. Update the URL in `~/.codex/config.toml`. In PowerShell, with today's domain in `$d`:

   ```powershell
   $d = "<ip-with-dashes>.sslip.io"
   $p = "$HOME\.codex\config.toml"
   [IO.File]::WriteAllText($p, ([IO.File]::ReadAllText($p) -replace 'https://[0-9-]+\.sslip\.io/mcp', "https://$d/mcp"))
   ```

   (Or open the file in Notepad and change only the `url =` line under `[mcp_servers.team_model_locker]`.)
   The token stays in the Windows user variable `TML_MCP_TOKEN`; it never goes in this file.
2. Fully close Codex (also from the system tray) and open it again.
3. Type `/mcp`: `team_model_locker` must be **Enabled · Authenticated (API key)**.

## C · Claude: re-add the connector (≈3 min)

A connector's URL cannot be edited, so remove and add it again:

1. claude.ai → **Settings → Connectors** → Team Model Locker → **⋯ → Remove**.
2. **Add custom connector**: name `Team Model Locker`, URL `https://<ip-with-dashes>.sslip.io/mcp`, header
   `Authorization` = `Bearer <member token>` (copy the value from the Windows variable `TML_MCP_TOKEN`, without a
   screenshot).
3. The page must show **Connected**. A free plan allows only one custom connector.

## D · Session Manager: prepare the agent (≈3 min)

The container's `/tmp` is emptied at every restart, so copy the agent in again:

```bash
read -s -p "NVIDIA key: " LLM_API_KEY; echo; export LLM_API_KEY
set -a; . ./.env; set +a
export LLM_PROVIDER=openai_compat LLM_BASE_URL=https://integrate.api.nvidia.com/v1 \
       LLM_MODEL='nvidia/nemotron-3.5-super-vl-120b-a12b' MCP_URL=https://$SITE_ADDRESS/mcp
tar -c agent | docker compose exec -T mcp tar -x -C /tmp
clear
```

Check the key without showing it: `echo "${LLM_API_KEY:0:6}"` must print `nvapi-`. Leave this window open: the
variables live only in this shell.

## E · Open before the discussion starts

| Window | What |
|---|---|
| Browser tab 1 | `https://<domain>/` the dashboard, signed in as the member (the lead in a second window for the promotion), and `/docs` |
| Browser tab 2 | the presentation |
| Browser tab 3 | `docs/Team-Model-Locker-Final-Report.pdf`, the fallback for anything that cannot run live |
| Browser tab 4 | the GitHub repository |
| Session Manager | the shell prepared in D, in `/opt/team-model-locker` |
| Claude | a new chat with the Team Model Locker connector on |
| Codex | a new chat; `/mcp` already checked |
| A terminal on the laptop | for the 401 check |

## F · Live demo order and commands

| # | Shows | Command or action | Expected |
|---|---|---|---|
| 1 | Both workflows end to end (core) | `BASE_URL=https://$SITE_ADDRESS MEMBER_TOKEN=$SEED_MEMBER_TOKEN LEAD_TOKEN=$SEED_LEAD_TOKEN bash tests/smoke/workflows.sh` | `29/29 passed` |
| 2 | Token required on MCP | laptop: `curl -si -X POST https://<domain>/mcp \| head -3` | `401` + `WWW-Authenticate: Bearer` |
| 3 | Agent as the lead | `TML_TOKEN=$SEED_LEAD_TOKEN docker compose exec -it -e PYTHONPATH=/tmp -e MCP_URL -e TML_TOKEN -e LLM_PROVIDER -e LLM_BASE_URL -e LLM_MODEL -e LLM_API_KEY mcp python -m agent "Find the latest version of dataset sentiment-reviews, rank its runs by F1 and promote the winner"` | 5 tools discovered, chained calls, `[y/N]` → `y`, promotion succeeds |
| 4 | Agent as a member | the same command with `TML_TOKEN=$SEED_MEMBER_TOKEN` | promotion refused with 403 and reported |
| 5 | Claude | ask *"Use the Team Model Locker tools: what is the best f1 run on the latest sentiment-reviews version, and which checkpoint version did it produce?"*; expand the tool calls | distilbert-v2, F1 0.91 |
| 6 | Codex | the same question; expand **Worked for …** to show the tool calls | the same answer |

Do **not** upload a new version of `sentiment-reviews` during the demo: the newest version would have no runs and steps
3–6 would have nothing to rank. The end-to-end script in step 1 uses its own dataset name, so it is safe.

## G · If something fails live

| Symptom | Cause | Fix |
|---|---|---|
| Browser cannot open the site | old domain | use today's domain from `preflight.sh` |
| Claude or Codex cannot connect | URL still has yesterday's domain | steps B and C |
| Codex shows the server but not authenticated | Codex started before `TML_MCP_TOKEN` was set | close Codex fully and reopen |
| `421 Invalid Host header` from `/mcp` | `MCP_ALLOWED_HOSTS` out of date | `sudo systemctl restart model-locker`, then `preflight.sh` |
| Agent: `401` from `integrate.api.nvidia.com` | key missing or mistyped in this shell | step D again; the prefix must be `nvapi-` |
| Agent: `429` | free-tier rate limit | wait a minute and run again |
| Agent: `No module named agent` | the container was restarted | `tar -c agent \| docker compose exec -T mcp tar -x -C /tmp` |
| Anything else | | show the matching page of the final report (Part II) and explain it |

## H · After the discussion

1. **EC2 → `tml-app` → Stop instance** (EBS keeps the data; the stack returns at the next start).
2. If a token was shown anywhere, rotate it (member token shown here; use `SEED_LEAD_TOKEN` for the lead):

   ```bash
   NEW=$(python3 -c "import secrets; print(secrets.token_hex(24))")
   sed -i "s/^SEED_MEMBER_TOKEN=.*/SEED_MEMBER_TOKEN=$NEW/" .env; unset NEW
   docker compose up -d api
   ```

   Then update `TML_MCP_TOKEN` in Windows and the Claude connector header.
3. Delete the NVIDIA key at build.nvidia.com → API Keys when the bonus is graded.
4. After grading, run the [cleanup checklist](cleanup-checklist.md).
