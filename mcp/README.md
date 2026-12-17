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
