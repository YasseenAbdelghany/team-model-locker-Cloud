# mcp/ · MCP server (bonus)

> Optional bonus work (BONUS-01, #23). Lives on the bonus branches only and is never merged into `main` before the
> core is graded.

**Owners:** Mostafa (tools, BONUS-01b #25), Muhammed (authentication, BONUS-01c #26), Arsany (container and proxy, BONUS-01e #28)

A separate container in the Compose stack, served by Caddy at `https://<domain>/mcp` over the **Streamable HTTP**
transport (stateless, JSON responses). It listens on the internal port 8001, calls the application API at
`http://api:8000` with the **caller's own bearer token**, and **never touches the database**: it has no database
credentials and is not on the database network.

## Tools

| Tool | Kind | Input schema | Calls | Description |
|---|---|---|---|---|
| `whoami` | read | none | `GET /me` | Username and role this token acts as |
| `list_dataset_versions` | read | `dataset_name`: string, `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$` | `GET /artifacts?kind=dataset`, `GET /artifacts/{id}/versions` | Every version of one dataset, newest first, plus the latest committed one |
| `rank_runs` | read | `dataset_version_id`: UUID; `metric`: one of `MCP_METRICS` (default `f1`); `limit`: 1–20 (default 5) | `GET /leaderboard` | Runs on exactly that dataset version, best first, with their checkpoint versions |
| `get_run` | read | `run_id`: UUID | `GET /runs/{id}` | One run with its metrics and exact versions |
| `promote_release` | **write** (lead only) | `run_id`: UUID; `note`: string, 1–500 characters | `POST /releases` | Promotes the run's checkpoint version to release; a member gets `403` |

Read tools carry `readOnlyHint: true` and the write tool carries `readOnlyHint: false`, so clients (and our agent,
which asks before any write) can tell them apart. Inputs are validated by the schema before any API call, and the
API validates again.

## Authentication (BONUS-01c #26)

Every request to `/mcp` needs `Authorization: Bearer <token>`. A middleware in front of the MCP layer checks it
**before any tool runs**:

| Request | Answer |
|---|---|
| no `Authorization` header, or not `Bearer <token>` | `401` + `WWW-Authenticate: Bearer`, nothing else runs |
| a token the API does not know | `401` (`error="invalid_token"`) |
| the API is down | `503` |
| a valid token | the MCP request runs as that user |

The token is resolved with `GET /me` on the API, the single source of truth for users and roles. The answer is cached
for `MCP_AUTH_CACHE_SECONDS` (30 s), keyed by the token's SHA-256, so a rotated or revoked token stops working within
30 s. Roles are enforced by the API, not copied here: `promote_release` as a **member** gets `403` from `POST /releases`.
Rejections are logged with the client address and the reason (`missing_token`, `malformed_token`, `invalid_token`),
never the token:
```
WARNING tml.mcp.auth mcp_auth outcome=denied reason=invalid_token client=203.0.113.7 path=/mcp
```

The application has no teams, so "per-user" means per user and role: every user sees the team's data, and only a
lead can write a release. There is no shared MCP token: each person connects with their own API token.

### Tokens

| Token | User | Use |
|---|---|---|
| `SEED_MEMBER_TOKEN` | `member-demo` (member) | **read-only demo token**: every read tool, `promote_release` is refused with `403` |
| `SEED_LEAD_TOKEN` | `lead-demo` (lead) | the promotion in the demo |

**Create.** Generate a long random value on your own machine and put it only in `.env` on the server:
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```
The API stores the SHA-256 of `SEED_*` tokens at start-up (`docker compose up -d api` after editing `.env`).

**Set in a client.** Keep the token in an environment variable (`TML_MCP_TOKEN` for Codex, `TML_TOKEN` for the agent),
or paste it into the client's secret header field (Claude custom connector). Never in Git, a config file in the
repository, a screenshot, the video or a command-line argument.

**Rotate.** Generate a new value, replace it in `.env`, run `docker compose up -d api`, update your client. The old
token is refused by the API at once and by the MCP server within `MCP_AUTH_CACHE_SECONDS`.

**If a token leaks** (pushed, pasted, shown on screen): rotate it as above straight away, check the MCP log for
`mcp_call caller=<user>` lines you do not recognise, and if it reached Git, rotate first and then remove it from
history; a removed commit does not un-leak a token.

### Tests

```bash
pip install -r mcp/requirements-dev.txt
python -m pytest -q mcp/tests          # in-process, stand-in API: 401/403/validation/caching/no token in logs

# against the running stack (tokens from the environment, never printed)
MCP_URL=https://localhost/mcp TML_INSECURE=1 TML_MEMBER_TOKEN=... TML_LEAD_TOKEN=... python mcp/e2e_auth.py
python mcp/e2e_auth.py --promote       # also checks the lead promotion (writes a release)
```
Checks: no token → `401`, wrong token → `401`, member `promote_release` → `403`, lead → success, invalid input refused.

## Errors

API errors reach the model as short tool errors, without internals: `401 unauthorized`, `403 forbidden: this action
needs the lead role`, `404 not found: …`, `409 conflict: …`, `422 invalid input: …`. Anything else is reported as
"the API could not complete the request".

## Call log

One line per tool call, never a token:
```
2026-12-18 10:02:11 INFO tml.mcp mcp_call caller=lead-demo tool=promote_release outcome=ok ms=21
2026-12-18 10:02:30 INFO tml.mcp mcp_call caller=member-demo tool=promote_release outcome=denied ms=9
```
`outcome` is `ok`, `denied` (401/403) or `error`.

## Settings (environment)

| Variable | Default | Meaning |
|---|---|---|
| `API_BASE_URL` | `http://api:8000` | The API on the internal network |
| `MCP_METRICS` | `f1,accuracy,precision,recall,auc,loss` | Metric allow-list for `rank_runs` |
| `MCP_AUTH_CACHE_SECONDS` | `30` | How long a token → user lookup is cached |
| `MCP_ALLOWED_HOSTS` | empty | Optional Host allow-list, e.g. the sslip.io name |
| `MCP_PORT` | `8001` | Internal port |

## Check it

```bash
pip install -r mcp/requirements.txt
export TML_TOKEN=<token>                     # environment only, never a command-line argument
python mcp/check_tools.py https://<domain>/mcp sentiment-reviews
```
The [MCP Inspector](https://github.com/modelcontextprotocol/inspector) works too: transport "Streamable HTTP",
URL `https://<domain>/mcp`, header `Authorization: Bearer <token>`.
