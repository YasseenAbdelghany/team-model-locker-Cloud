"""End-to-end auth checks against a running MCP endpoint (BONUS-01c #26).

    MCP_URL=https://localhost/mcp TML_INSECURE=1 \
    TML_MEMBER_TOKEN=... TML_LEAD_TOKEN=... python mcp/e2e_auth.py [--promote]

Checks: no token -> 401, wrong token -> 401, member promote_release -> 403, lead reads work.
With --promote the lead also promotes the best run on sentiment-reviews (this WRITES a release).
Tokens come from the environment only and are never printed.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = os.getenv("MCP_URL", "https://localhost/mcp")
VERIFY = os.getenv("TML_INSECURE") != "1"
INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "e2e", "version": "1"}}}
failures = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global failures
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  - ' + detail if detail else ''}")


async def raw_status(headers: dict) -> int:
    async with httpx2.AsyncClient(verify=VERIFY, timeout=20) as c:
        r = await c.post(URL, json=INIT, headers={"Accept": "application/json, text/event-stream", **headers})
        return r.status_code


async def tool(token: str, name: str, args: dict):
    async with httpx2.AsyncClient(verify=VERIFY, timeout=30, headers={"Authorization": f"Bearer {token}"}) as c:
        async with streamable_http_client(URL, http_client=c) as (r, w, *_):
            async with ClientSession(r, w) as s:
                await s.initialize()
                return await s.call_tool(name, args)


def body(res) -> dict:
    return json.loads(res.content[0].text)


async def main() -> int:
    member, lead = os.getenv("TML_MEMBER_TOKEN"), os.getenv("TML_LEAD_TOKEN")
    if not member or not lead:
        print("set TML_MEMBER_TOKEN and TML_LEAD_TOKEN in the environment")
        return 2
    s = await raw_status({})
    check("no token -> 401", s == 401, f"got {s}")
    s = await raw_status({"Authorization": "Bearer not-a-real-token"})
    check("wrong token -> 401", s == 401, f"got {s}")
    s = await raw_status({"Authorization": f"Bearer {member}"})
    check("member token -> 200 initialize", s == 200, f"got {s}")

    me = await tool(member, "whoami", {})
    check("member whoami", not me.is_error and body(me)["role"] == "member")
    ds = await tool(member, "list_dataset_versions", {"dataset_name": "sentiment-reviews"})
    check("member list_dataset_versions", not ds.is_error)
    latest = body(ds)["latest_committed"] if not ds.is_error else None
    run_id = None
    if latest:
        board = await tool(member, "rank_runs", {"dataset_version_id": latest["id"], "metric": "f1", "limit": 5})
        check("member rank_runs", not board.is_error)
        rows = body(board)["runs"] if not board.is_error else []
        run_id = rows[0]["run_id"] if rows else None
    bad = await tool(member, "rank_runs", {"dataset_version_id": "x", "metric": "f1"})
    check("invalid input rejected", bad.is_error)

    target = run_id or "00000000-0000-0000-0000-000000000000"
    denied = await tool(member, "promote_release", {"run_id": target, "note": "e2e: member must be refused"})
    check("member promote_release -> 403", denied.is_error and " 403 " in f" {denied.content[0].text} ",
          denied.content[0].text[:80])

    if "--promote" in sys.argv:
        if not run_id:
            check("lead promote_release", False, "no run on the latest sentiment-reviews version")
        else:
            ok = await tool(lead, "promote_release", {"run_id": run_id, "note": "e2e: lead promotion"})
            check("lead promote_release -> success", not ok.is_error, ok.content[0].text[:80])
    else:
        lw = await tool(lead, "whoami", {})
        check("lead whoami (run with --promote to test the write)", not lw.is_error and body(lw)["role"] == "lead")
    print(f"\n{'all checks passed' if failures == 0 else f'{failures} check(s) failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
