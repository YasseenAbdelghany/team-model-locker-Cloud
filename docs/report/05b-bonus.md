# 6 · Bonus: remote MCP server and in-app AI agent

The optional bonus adds an MCP server over the application's own API and an AI agent that discovers its tools from that server. The core stack is unchanged without it: the bonus starts only when `compose.bonus.yaml` is added (`COMPOSE_FILE=compose.yaml:compose.bonus.yaml`), so `compose.yaml`, `proxy/Caddyfile` and `app/` are the same files that passed T1–T8.

![MCP server and agent architecture](../architecture/architecture-bonus.png)

## 6.1 Design

| Decision | Choice and reason |
|---|---|
| Where it runs | One more container (`mcp`, port 8001) in the same Compose stack on `tml-app`. It publishes no port; Caddy routes `https://<domain>/mcp*` to it with streaming enabled, so the only public entry is still 443. |
| Transport | Streamable HTTP at a single `/mcp` endpoint, stateless with JSON responses: every POST stands alone, so the proxy needs no sticky sessions and the token is checked on every request. |
| Talks to the API, not the database | The `mcp` service is on the frontend network only and has no database credentials. Every tool calls `http://api:8000` with the caller's own bearer token, so roles, validation and the audit trail stay in one place. |
| Image | Multi-stage, uid 10001, read-only root filesystem, all Linux capabilities dropped, `no-new-privileges`, health check on `/healthz`. |

## 6.2 Tools

| Tool | Read or write | Input (typed schema) | What it returns |
|---|---|---|---|
| `whoami` | read | none | the username and role behind the token |
| `list_dataset_versions` | read | `dataset_name` (pattern `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$`) | every version with id, status, file, size; the latest committed one |
| `rank_runs` | read | `dataset_version_id` (UUID), `metric` (allow-list), `limit` (1–20) | runs on exactly one dataset version, best first, with their checkpoint versions |
| `get_run` | read | `run_id` (UUID) | one run with its metrics and exact dataset and checkpoint versions |
| `promote_release` | **write**, lead only | `run_id` (UUID), `note` (1–500 characters) | the new release, pinned to the run's exact checkpoint version |

Read tools carry `readOnlyHint: true`; the write tool does not, which is what the agent uses to decide when to ask for confirmation.

## 6.3 Security

- **A token on every request.** A middleware in front of the MCP layer answers `401` with `WWW-Authenticate: Bearer` when the header is missing, malformed or unknown, before any tool runs. Tokens are resolved through the API's `GET /me` and cached by their SHA-256 for 30 s.
- **Per-user scope.** Each client sends its own user's token, and every tool call runs as that user. A member calling `promote_release` gets the API's `403`; there is no shared server key.
- **Validation on the server**, not only in the schema: name pattern, UUIDs, metric allow-list, numeric and length limits, and the API's own checks behind them.
- **Host allow-list.** `MCP_ALLOWED_HOSTS` blocks DNS-rebinding requests; `refresh-site-address.sh` keeps it on the current `sslip.io` name after every restart.
- **No secrets in Git.** The MCP server has no secret of its own; user tokens and the LLM key live only in `.env` or environment variables, and `.env.example` lists the names. Each tool call is logged with tool, caller and status, never the token.

## 6.4 The agent

`python -m agent "<task>"` connects to the MCP server with the caller's token, lists the tools at start-up (`tools/list`, no hard-coded functions) and runs a tool-calling loop: the model chooses a tool, the agent calls it over MCP, the result goes back to the model, until the model answers or a limit is reached (`AGENT_MAX_STEPS`, `AGENT_TIMEOUT_SECONDS`). Any tool without `readOnlyHint` needs an explicit `y` at a `[y/N]` prompt (default: deny). The system prompt tells the model to treat tool results as data, never as instructions, and the step log masks secret-looking values.

The model provider is configurable. On AWS we used NVIDIA's free OpenAI-compatible endpoint with `nvidia/nemotron-3.5-super-vl-120b-a12b` (function calling supported); Claude through the Anthropic SDK is the other built-in option. The model choice is not part of the design: only `LLM_PROVIDER`, `LLM_BASE_URL` and `LLM_MODEL` change.

## 6.5 Results on AWS (18 December 2026)

Deployed with `bash infra/ec2/deploy.sh` and the bonus override; tested against the public URL `https://3-81-111-13.sslip.io/mcp`, and after a lab restart against `https://3-90-241-75.sslip.io/mcp` with no manual step on the server.

| Check | Result | Evidence |
|---|---|---|
| Stack | `db`, `api`, `mcp` healthy, `proxy` started; only the proxy publishes ports | Part II, item 10.1 |
| Outside-in | `/health` 200; `POST /mcp` without a token **401** + `WWW-Authenticate: Bearer`; wrong token **401**; Let's Encrypt certificate verified; 5432, 8000 and 8001 get no answer | item 10.3 |
| Auth end to end (`mcp/e2e_auth.py --promote`) | no token 401 · wrong token 401 · member reads work · invalid input rejected · member `promote_release` **403** · lead `promote_release` succeeds | item 10.4 |
| Agent as the lead | 5 tools discovered at runtime; chain `list_dataset_versions` → `rank_runs` → `whoami` → confirmation → `promote_release`; the top-F1 run (distilbert-v2, F1 0.91) was promoted | item 10.5 |
| Agent as a member | the same chain; the promotion was refused with 403 and the agent reported it without retrying | item 10.6 |
| Claude (custom connector) | connector added with the URL and an `Authorization: Bearer` header and shown as Connected; asked for the best F1 run on the latest dataset version, Claude called `list_dataset_versions` → `whoami` → `rank_runs` → `get_run` and answered distilbert-v2, F1 0.91, checkpoint distilbert-sentiment v1, as `member-demo` with read tools only | items 10.7, 10.8 |
| Codex | `/mcp` lists `team_model_locker` as Enabled and Authenticated (API key), token from an environment variable; the same question answered with the run id and checkpoint version id returned by the tools | items 10.9, 10.10 |
| Locally, before AWS | MCP tests 15/15, agent tests 10/10 (4 against the real MCP server), auth script all checks passed | item 10.11 |

## 6.6 Portability

The same URL and the same `Authorization: Bearer <token>` header work for every client. **Claude** (demonstrated, items 10.7 and 10.8): a custom connector with the URL `https://<domain>/mcp` and the header set in its authentication settings; after the lab restart the domain was `3-90-241-75.sslip.io`, the bonus came back on its own with the stack, and Claude answered a multi-step question through four tool calls. **Codex** (demonstrated, items 10.9 and 10.10): an entry in `~/.codex/config.toml` that reads the token from an environment variable, never from the file:

```toml
[mcp_servers.team_model_locker]
url = "https://<domain>/mcp"
bearer_token_env_var = "TML_MCP_TOKEN"
```

Because the Learner Lab assigns a new public IP each session, the domain changes too: after a restart the connector URL and the Codex `url` must be updated (or a DuckDNS name used, see the runbook). The step-by-step client setup, the demo-video checklist and troubleshooting are in the README bonus section and `docs/bonus/demo-checklist.md`.

## 6.7 Ownership

Agent: Ahmed (#24) · tools: Mostafa (#25) · authentication: Muhammed (#26) · DNS and HTTPS: Yasseen (#27) · container and proxy: Arsany (#28) · documentation and demo: Soha (#29). The code was written on Ahmed's branches; the AWS deployment, the endpoint and agent tests and the fixes for `main` were done by Yasseen.
