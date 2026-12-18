"""Calls to the application API on behalf of the MCP caller (BONUS-01b #25).

Every call forwards the caller's own bearer token, so the API decides who the caller is and what they may do
(lead-only promotion, validation). API errors become short tool errors; internals are never passed on.
Each tool call writes one log line: caller, tool, outcome, duration. Tokens are never logged.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import httpx2
from mcp.server.mcpserver.exceptions import ToolError

from . import config

log = logging.getLogger("tml.mcp")
_http = httpx2.AsyncClient(base_url=config.API_BASE_URL, timeout=config.API_TIMEOUT_SECONDS)

# What the model sees for each API status. 404/409/422 carry the API's own user-facing message.
_ERRORS = {
    401: "unauthorized: the bearer token is missing or invalid",
    403: "forbidden: this action needs the lead role",
    404: "not found",
    409: "conflict",
    422: "invalid input",
}


class Outcome:
    """Collects the outcome of one tool call for its log line."""

    def __init__(self, tool: str, caller: str):
        self.tool, self.caller, self.status = tool, caller, "ok"
        self.start = time.perf_counter()

    def write(self) -> None:
        log.info("mcp_call caller=%s tool=%s outcome=%s ms=%.0f", self.caller, self.tool, self.status,
                 (time.perf_counter() - self.start) * 1000)


def _detail(resp: httpx2.Response) -> str | None:
    try:
        detail = resp.json().get("detail")
    except ValueError:
        return None
    if isinstance(detail, list):   # FastAPI validation errors
        return "; ".join(f"{'.'.join(map(str, d.get('loc', [])[1:]))}: {d.get('msg')}" for d in detail)
    return detail if isinstance(detail, str) else None


async def request(token: str, method: str, path: str, *, outcome: Outcome, params: dict | None = None,
                  body: dict | None = None) -> Any:
    try:
        resp = await _http.request(method, path, params=params, json=body,
                                   headers={"Authorization": f"Bearer {token}"})
    except httpx2.HTTPError:
        outcome.status = "error"
        raise ToolError("the Team Model Locker API is unreachable; try again shortly")
    if resp.status_code >= 400:
        outcome.status = "denied" if resp.status_code in (401, 403) else "error"
        message = _ERRORS.get(resp.status_code, "the API could not complete the request")
        if resp.status_code in (404, 409, 422) and (detail := _detail(resp)):
            message = f"{message}: {detail}"
        raise ToolError(f"{resp.status_code} {message}")
    return resp.json()


async def whoami(token: str) -> dict | None:
    """{username, role} for a valid token, None for an invalid one (GET /me is the single source of truth)."""
    resp = await _http.get("/me", headers={"Authorization": f"Bearer {token}"})
    if resp.status_code == 401:
        return None
    resp.raise_for_status()
    return resp.json()
