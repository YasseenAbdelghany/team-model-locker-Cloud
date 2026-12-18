"""BONUS-01a tests: a real MCP server over Streamable HTTP (in-process stand-in for BONUS-01b #25)
and a scripted LLM, so the loop, discovery, auth and confirmation are tested without a provider key.

Run from the repository root:  pip install -r agent/requirements-dev.txt && pytest agent/tests
"""
import asyncio
import contextvars
import json
import socket
import threading
import time

import pytest
import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from starlette.responses import JSONResponse

from agent import core

TOKENS = {"lead-token-test": "lead", "member-token-test": "member"}   # test-only values
caller_role: contextvars.ContextVar[str] = contextvars.ContextVar("caller_role")
RUNS = [{"run_id": "r1", "f1": 0.88}, {"run_id": "r2", "f1": 0.93}, {"run_id": "r3", "f1": 0.90}]
promoted: list[str] = []

server = MCPServer("tml-test")
READ = ToolAnnotations(read_only_hint=True)


@server.tool(annotations=READ)
def find_latest_version(kind: str, name: str) -> dict:
    """Latest committed version of an artifact."""
    return {"kind": kind, "name": name, "version_id": "dv-3", "version": 3}


@server.tool(annotations=READ)
def leaderboard(dataset_version_id: str, metric: str = "f1") -> list[dict]:
    """Runs on one dataset version, best first."""
    return sorted(RUNS, key=lambda r: r[metric], reverse=True)


@server.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False))
def promote_release(run_id: str) -> dict:
    """Promote a run's checkpoint to release. Lead only."""
    if caller_role.get() != "lead":
        raise ToolError("403: team lead role required")
    promoted.append(run_id)
    return {"released_run_id": run_id}


def build_app():
    inner = server.streamable_http_app()

    async def app(scope, receive, send):
        if scope["type"] == "http":
            auth = dict(scope["headers"]).get(b"authorization", b"").decode()
            role = TOKENS.get(auth.removeprefix("Bearer "))
            if role is None:
                await JSONResponse({"detail": "invalid token"}, 401,
                                   headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
                return
            caller_role.set(role)
        await inner(scope, receive, send)
    return app


@pytest.fixture(scope="module")
def mcp_url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(build_app(), host="127.0.0.1", port=port, log_level="warning",
                                        lifespan="on"))
    threading.Thread(target=srv.run, daemon=True).start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp"
    srv.should_exit = True


class ScriptedLLM:
    """Plays the demo task: find latest dataset -> leaderboard -> promote the best run -> answer.

    It reads tool names from what the agent discovered and ids from tool results, like a real model would.
    """
    seen_tools: list[str] = []

    def __init__(self, tools, task):
        ScriptedLLM.seen_tools = [t["name"] for t in tools]
        self.turn, self.last = 0, None

    async def next(self):
        self.turn += 1
        if self.turn == 1:
            return None, [("c1", "find_latest_version", {"kind": "dataset", "name": "sentiment-reviews"})]
        if self.turn == 2:
            return None, [("c2", "leaderboard", {"dataset_version_id": json.loads(self.last)["version_id"]})]
        if self.turn == 3:
            best = json.loads(self.last)["result"][0]["run_id"]
            return None, [("c3", "promote_release", {"run_id": best})]
        return ("Promoted." if self.ok else f"Could not promote: {self.last}"), []

    def add_results(self, results):
        _, self.last, self.ok = results[-1]


async def yes(tool, args):
    return True


def run(task_token, confirm=core.deny_writes, url=None):
    return asyncio.run(core.run_agent("Find the latest version of dataset sentiment-reviews, rank its runs by "
                                      "F1 and promote the winner", task_token, confirm=confirm,
                                      llm_factory=ScriptedLLM, mcp_url=url))


def test_lead_chains_three_calls_and_promotes_the_winner(mcp_url):
    promoted.clear()
    result = run("lead-token-test", confirm=yes, url=mcp_url)
    assert [s.tool for s in result.steps] == ["find_latest_version", "leaderboard", "promote_release"]
    assert all(s.ok for s in result.steps)
    assert promoted == ["r2"]                      # best F1
    assert result.answer == "Promoted."


def test_member_promotion_is_refused_and_reported(mcp_url):
    promoted.clear()
    result = run("member-token-test", confirm=yes, url=mcp_url)
    assert result.steps[-1].tool == "promote_release" and not result.steps[-1].ok
    assert "lead role required" in result.answer
    assert promoted == []


def test_write_needs_confirmation(mcp_url):
    promoted.clear()
    result = run("lead-token-test", url=mcp_url)   # default confirm denies writes
    assert result.steps[-1].result == "declined by user"
    assert promoted == []


def test_tools_are_discovered_at_runtime(mcp_url):
    @server.tool(annotations=READ)
    def list_releases() -> list[dict]:
        """Release history."""
        return []
    run("lead-token-test", url=mcp_url)
    assert "list_releases" in ScriptedLLM.seen_tools   # new server tool, no agent change


def test_bad_token_is_reported_as_auth_error(mcp_url):
    with pytest.raises(core.AgentAuthError):
        run("not-a-token", url=mcp_url)


def test_secrets_are_masked_in_the_trace():
    assert core.redact({"run_id": "r1", "api_token": "abc", "Authorization": "x"}) == {
        "run_id": "r1", "api_token": "***", "Authorization": "***"}
