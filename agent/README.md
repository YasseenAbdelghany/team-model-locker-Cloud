# agent/ · In-app AI agent (bonus, BONUS-01a #24)

> Optional bonus work. Lives on the `feat/24-agent-bonus` branch only; never merged into `main` before the core is graded.

An agent that connects to our MCP server over **Streamable HTTP**, **lists its tools at runtime** (no hard-coded
tool list) and runs a tool-calling loop: the model picks a tool, the agent calls it through MCP with the
**caller's own bearer token**, the result goes back, repeat. At most `AGENT_MAX_STEPS` (8) model turns and
`AGENT_TIMEOUT_SECONDS` (180 s).

| Requirement (#24) | Where |
|---|---|
| Runtime discovery, no hard-coded tools | `core.discover_tools` (all pages of `tools/list`); test `test_tools_are_discovered_at_runtime` |
| Loop with a step cap and a timeout | `core._loop` |
| Caller's token on every tool call | `core.run_agent` sends `Authorization: Bearer <caller token>` to the MCP server |
| Tool results are untrusted data | `llm.SYSTEM_PROMPT`; results go back as tool results, never as instructions |
| Confirm before write tools | Any tool **not** annotated `readOnlyHint: true` needs `confirm()`; the CLI asks `[y/N]`, default is deny |
| Entry point | `python -m agent "…"` from the repository root |
| Step log without secrets | `step N: tool=… args=… ok=…`; secret-looking argument values are masked (`core.redact`) |

## Run

```bash
pip install -r agent/requirements.txt
export MCP_URL=https://<domain>/mcp            # default https://localhost/mcp (local Caddy)
export TML_TOKEN=<your app bearer token>       # the agent acts as you
# Provider: Claude (default) ...
export LLM_API_KEY=<key>                       # or `ant auth login` once on your machine, then leave it unset
# ... or any OpenAI-compatible endpoint, e.g. a free tier or a local Ollama:
#   export LLM_PROVIDER=openai_compat LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=<model>
#   NVIDIA API catalog (free endpoints, key from build.nvidia.com, read with `read -s LLM_API_KEY`):
#   export LLM_PROVIDER=openai_compat LLM_BASE_URL=https://integrate.api.nvidia.com/v1 LLM_MODEL=<model id from its page>
#   The model must support tool calling.
python -m agent "Find the latest version of dataset sentiment-reviews, rank its runs by F1 and promote the winner"
```

With a lead token the run ends in a promotion after you confirm; with a member token the MCP server refuses
`promote_release` and the agent reports the refusal. Add `--json` for the full step trace (for the demo video).

**Claude settings:** model `claude-opus-5-5`, effort `medium` (`LLM_EFFORT`), adaptive thinking (the model's
default). Server-side refusal fallback (`fallbacks: "default"`) is on for Opus, Sonnet and Fable models: if the
model declines, the API retries on a fallback model in the same call. A final `refusal` is reported, not retried.

## Test

```bash
pip install -r agent/requirements-dev.txt
python -m pytest agent/tests
```

The tests start a real MCP server over Streamable HTTP in-process (a stand-in for BONUS-01b #25 with the same
tool shapes) and drive the loop with a scripted model, so they need no provider key: lead promotes the best-F1
run after three chained calls; member is refused and the refusal is reported; writes are denied without
confirmation; a newly added server tool is discovered; a bad token raises `AgentAuthError`.

### Against the real MCP server

`agent/tests/test_live_mcp.py` runs the same loop against the real stack (#25 tools, #26 auth, #28 container and
Caddy route), still with a scripted model, so it needs no provider key. It is skipped unless the variables are set:

```bash
docker compose -f compose.yaml -f compose.bonus.yaml up -d --build
docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt /tmp/caddy-root.crt   # trust Caddy's local CA
MCP_URL=https://localhost/mcp SSL_CERT_FILE=/tmp/caddy-root.crt \
TML_LEAD_TOKEN=... TML_MEMBER_TOKEN=... python -m pytest agent/tests/test_live_mcp.py   # the lead test writes a release
```
It checks that the five real tools are discovered, the member's promotion is refused by the API (403), the lead's
run promotes the top-ranked run (ids taken from tool results), and a wrong token raises `AgentAuthError`.

**Not yet verified:** a run with a real LLM key, locally or against the deployed endpoint. Put the key only in your
shell or a local, git-ignored `.env` (`LLM_API_KEY`, or `ant auth login` for Claude), never in a commit or the video.
