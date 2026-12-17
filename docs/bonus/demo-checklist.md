# Bonus demo video checklist (BONUS-01f #29)

Bonus branches only. Record against the **deployed** endpoint `https://<domain>/mcp`. Keep it under the length the
teaching team set, and show each owner explaining their part.

## Before recording

- [ ] Lab started; `bash infra/network/verify-mcp-endpoint.sh <domain>` prints `RESULT: MCP endpoint reachable and locked down`
- [ ] Release history in a known state (note the latest release id) and at least two runs on the latest `sentiment-reviews` version
- [ ] Claude connector and Codex `url` point at **today's** domain
- [ ] Tokens and the LLM key live only in `.env` / environment variables. Close every window that shows `.env`,
      `config.toml` values, shell history or the connector's header field. Turn off terminal history echo for `export` lines
- [ ] Font size readable; notifications off

## Part 1 · Architecture and security (≈1 min)

- [ ] Show `docs/architecture/architecture-bonus.png`: clients → 443 → Caddy → `mcp` → API → DB
- [ ] Point at the three checks: ① 401 at the MCP middleware, ② 403 role check in the API, ③ agent confirmation
- [ ] `docker compose ps`: `mcp` healthy with **no published port**; `nc` to 5432/8000/8001 times out (from the verify script)
- [ ] `curl -sI -X POST https://<domain>/mcp` → `401` + `WWW-Authenticate: Bearer`

## Part 2 · In-app agent (≈1.5 min)

- [ ] `python -m agent "Find the latest version of dataset sentiment-reviews, rank its runs by F1 and promote the winner"` with the **lead** token
- [ ] Show the discovered tools list (runtime `tools/list`), the chained steps, the `[y/N]` confirmation before `promote_release`, and the final answer
- [ ] Same task with the **member** token: the promotion is refused (403) and the agent reports it
- [ ] `GET /releases` (or the leaderboard) shows the new release pinned to the exact checkpoint version

## Part 3 · Claude (≈1 min)

- [ ] Claude chat with the Team Model Locker connector on (member token)
- [ ] Ask: *"What is the best f1 run on the latest sentiment-reviews version, and which checkpoint version did it produce?"*
- [ ] Expand the tool calls (`list_dataset_versions` → `rank_runs` → `get_run`)

## Part 4 · Codex (≈1 min)

- [ ] `/mcp` in Codex lists `team_model_locker` and its five tools
- [ ] Ask the same question and show the tool calls
- [ ] If Codex is unavailable: show the TA's written approval and the approved alternative client instead

## After recording

- [ ] `docker compose logs mcp | grep mcp_call` shows the calls with `caller`, `tool`, `outcome`, `ms` and **no token**
- [ ] Watch the video once for any visible secret; if one shows, rotate it (mcp/README.md → Tokens) and re-record that part
- [ ] Link the video in the README bonus section and the report
