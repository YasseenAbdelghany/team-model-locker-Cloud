"""Agent against the REAL MCP server (BONUS-01a #24 with #25/#26/#28): skipped unless the stack is running.

    docker compose -f compose.yaml -f compose.bonus.yaml up -d --build
    MCP_URL=https://localhost/mcp SSL_CERT_FILE=<Caddy local root.crt> \
    TML_LEAD_TOKEN=... TML_MEMBER_TOKEN=... python -m pytest agent/tests/test_live_mcp.py

The model is scripted (no provider key), but discovery, auth, the five real tools, the API and the database are
real. The lead test WRITES one release. Tokens come from the environment and are never printed.
"""
import asyncio
import json
import os

import pytest

from agent import core

URL = os.getenv("MCP_URL", "")
LEAD, MEMBER = os.getenv("TML_LEAD_TOKEN", ""), os.getenv("TML_MEMBER_TOKEN", "")
pytestmark = pytest.mark.skipif(not (URL and LEAD and MEMBER), reason="needs MCP_URL, TML_LEAD_TOKEN, TML_MEMBER_TOKEN")
TASK = "Find the latest version of dataset sentiment-reviews, rank its runs by F1 and promote the winner"


class ChainLLM:
    """Plays the model: uses only tools it was given, and takes every id from the previous tool result."""

    def __init__(self, tools, task):
        self.names = {t["name"] for t in tools}
        self.turn, self.last = 0, None

    async def next(self):
        self.turn += 1
        if self.turn == 1:
            return None, [("c1", "list_dataset_versions", {"dataset_name": "sentiment-reviews"})]
        if self.turn == 2:
            dv = self.last["latest_committed"]["id"]
            return None, [("c2", "rank_runs", {"dataset_version_id": dv, "metric": "f1", "limit": 5})]
        if self.turn == 3:
            self.best = self.last["runs"][0]["run_id"]
            return None, [("c3", "promote_release", {"run_id": self.best, "note": "agent: best f1 on latest version"})]
        return f"done: {self.last}", []

    def add_results(self, results):
        _, text, ok = results[-1]
        self.last = json.loads(text) if ok else {"error": text}


async def yes(tool, args):
    return True


def run(token, confirm=yes):
    return asyncio.run(core.run_agent(TASK, token, confirm=confirm, llm_factory=ChainLLM, mcp_url=URL))


def test_discovers_the_real_tools():
    res = run(MEMBER, confirm=core.deny_writes)
    assert {"list_dataset_versions", "rank_runs", "get_run", "promote_release"} <= set(res.tools_discovered)


def test_member_is_refused_by_the_api():
    res = run(MEMBER)
    assert [s.tool for s in res.steps] == ["list_dataset_versions", "rank_runs", "promote_release"]
    assert not res.steps[-1].ok and "403" in str(res.steps[-1].result)


def test_lead_promotes_the_best_run():
    res = run(LEAD)
    assert all(s.ok for s in res.steps), [s.result for s in res.steps]
    ranked = res.steps[1].result["runs"]
    assert res.steps[2].result["run_id"] == ranked[0]["run_id"]       # the winner, not a guessed id


def test_wrong_token_is_an_auth_error():
    with pytest.raises(core.AgentAuthError):
        run("not-a-real-token")
