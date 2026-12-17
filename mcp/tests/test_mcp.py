"""MCP server tests against a stand-in application API (BONUS-01b #25, BONUS-01c #26).

No Docker, database or network: the API is an httpx2 MockTransport and the MCP app runs in-process.
The same checks run against the real Compose stack with e2e_auth.py.
"""
from __future__ import annotations

import json
import logging
import uuid

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from tml_mcp import api, auth, server

LEAD, MEMBER = "lead-test-token-1111", "member-test-token-2222"
USERS = {LEAD: {"username": "lead-demo", "role": "lead"}, MEMBER: {"username": "member-demo", "role": "member"}}
DS_ID, DSV_ID, RUN_ID = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
calls: list[str] = []


def fake_api(request: httpx2.Request) -> httpx2.Response:
    calls.append(f"{request.method} {request.url.path}")
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    user = USERS.get(token)
    if user is None:
        return httpx2.Response(401, json={"detail": "invalid bearer token"})
    path = request.url.path
    if path == "/me":
        return httpx2.Response(200, json=user)
    if path == "/artifacts":
        return httpx2.Response(200, json=[{"id": DS_ID, "name": "sentiment-reviews", "kind": "dataset"}])
    if path == f"/artifacts/{DS_ID}/versions":
        return httpx2.Response(200, json=[{"id": DSV_ID, "version": 1, "status": "committed", "filename": "a.csv"}])
    if path == "/leaderboard":
        return httpx2.Response(200, json={"dataset_version_id": request.url.params["dataset_version_id"],
                                          "metric": request.url.params["metric"], "runs": []})
    if path == f"/runs/{RUN_ID}":
        return httpx2.Response(200, json={"id": RUN_ID, "name": "r1", "metrics": {"f1": 0.9}})
    if path.startswith("/runs/"):
        return httpx2.Response(404, json={"detail": "run not found"})
    if path == "/releases" and request.method == "POST":
        if user["role"] != "lead":
            return httpx2.Response(403, json={"detail": "lead role required"})
        body = json.loads(request.content)
        return httpx2.Response(201, json={"id": str(uuid.uuid4()), "run_id": body["run_id"], "note": body["note"]})
    return httpx2.Response(404, json={"detail": "not found"})


@pytest.fixture(autouse=True)
def stub_api(monkeypatch):
    monkeypatch.setattr(api, "_http", httpx2.AsyncClient(base_url="http://api:8000",
                                                         transport=httpx2.MockTransport(fake_api)))
    auth._cache.clear()
    calls.clear()


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def app():
    wrapped = server.build_app()          # a session manager runs once, so one app per test
    async with wrapped.inner.router.lifespan_context(wrapped.inner):
        yield wrapped


def http(app, token: str | None, **extra) -> httpx2.AsyncClient:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    headers.update(extra)
    return httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://localhost", headers=headers)


async def call(app, token: str, tool: str, args: dict):
    async with http(app, token) as client, streamable_http_client("http://localhost/mcp", http_client=client) as (r, w, *_):
        async with ClientSession(r, w) as session:
            await session.initialize()
            return await session.call_tool(tool, args)


INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}
ACCEPT = {"Accept": "application/json, text/event-stream"}


@pytest.mark.anyio
async def test_healthz_is_open(app):
    async with http(app, None) as c:
        assert (await c.get("/healthz")).status_code == 200


@pytest.mark.anyio
async def test_no_token_is_401_before_mcp(app, caplog):
    async with http(app, None, **ACCEPT) as c:
        resp = await c.post("/mcp", json=INIT)
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"].startswith("Bearer")
    assert calls == []                       # rejected before any API call or tool


@pytest.mark.anyio
async def test_malformed_header_is_401(app):
    async with http(app, None, Authorization="Basic abc", **ACCEPT) as c:
        assert (await c.post("/mcp", json=INIT)).status_code == 401


@pytest.mark.anyio
async def test_wrong_token_is_401_and_not_logged(app, caplog):
    caplog.set_level(logging.INFO)
    async with http(app, "wrong-token-zzzz", **ACCEPT) as c:
        resp = await c.post("/mcp", json=INIT)
    assert resp.status_code == 401
    assert "invalid_token" in resp.headers["www-authenticate"]
    assert "wrong-token-zzzz" not in caplog.text
    assert "reason=invalid_token" in caplog.text


@pytest.mark.anyio
async def test_token_lookup_is_cached(app):
    async with http(app, LEAD, **ACCEPT) as c:
        for _ in range(3):
            assert (await c.post("/mcp", json=INIT)).status_code == 200
    assert calls.count("GET /me") == 1


@pytest.mark.anyio
async def test_tools_listed_with_read_and_write_hints(app):
    async with http(app, MEMBER) as client, streamable_http_client("http://localhost/mcp", http_client=client) as (r, w, *_):
        async with ClientSession(r, w) as session:
            await session.initialize()
            tools = {t.name: t for t in (await session.list_tools()).tools}
    assert set(tools) == {"whoami", "list_dataset_versions", "rank_runs", "get_run", "promote_release"}
    assert tools["promote_release"].annotations.read_only_hint is False
    assert tools["rank_runs"].annotations.read_only_hint is True


@pytest.mark.anyio
async def test_member_reads(app, caplog):
    caplog.set_level(logging.INFO)
    res = await call(app, MEMBER, "list_dataset_versions", {"dataset_name": "sentiment-reviews"})
    assert not res.is_error
    assert json.loads(res.content[0].text)["latest_committed"]["id"] == DSV_ID
    assert "caller=member-demo tool=list_dataset_versions outcome=ok" in caplog.text
    assert MEMBER not in caplog.text


@pytest.mark.anyio
async def test_member_promote_is_403(app, caplog):
    caplog.set_level(logging.INFO)
    res = await call(app, MEMBER, "promote_release", {"run_id": RUN_ID, "note": "best f1"})
    assert res.is_error and ": 403 " in res.content[0].text
    assert "tool=promote_release outcome=denied" in caplog.text


@pytest.mark.anyio
async def test_lead_promote_succeeds(app):
    res = await call(app, LEAD, "promote_release", {"run_id": RUN_ID, "note": "best f1"})
    assert not res.is_error
    assert json.loads(res.content[0].text)["run_id"] == RUN_ID


@pytest.mark.anyio
@pytest.mark.parametrize("tool,args", [
    ("rank_runs", {"dataset_version_id": "not-a-uuid"}),
    ("rank_runs", {"dataset_version_id": DSV_ID, "metric": "drop table"}),
    ("rank_runs", {"dataset_version_id": DSV_ID, "limit": 500}),
    ("promote_release", {"run_id": RUN_ID, "note": ""}),
    ("list_dataset_versions", {"dataset_name": "../etc"}),
])
async def test_validation_rejects_before_api(app, tool, args):
    res = await call(app, LEAD, tool, args)
    assert res.is_error
    assert not [c for c in calls if c != "GET /me"]   # no data call reached the API


@pytest.mark.anyio
async def test_unknown_run_is_404(app):
    res = await call(app, MEMBER, "get_run", {"run_id": str(uuid.uuid4())})
    assert res.is_error and ": 404 " in res.content[0].text
