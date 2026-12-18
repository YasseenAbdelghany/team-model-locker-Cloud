"""Bearer-token authentication for the MCP endpoint (BONUS-01c #26).

Every request to /mcp needs `Authorization: Bearer <token>`. The middleware answers 401 before the MCP
layer sees the request when the header is missing, malformed or the token is unknown, so no tool can run
without a valid user. The token is resolved with GET /me on the application API (the single source of
truth for users and roles) and the answer is cached for MCP_AUTH_CACHE_SECONDS, keyed by the token's
SHA-256. Role checks (lead-only promote_release) stay in the API, which answers 403 for a member.

Tokens are never logged. Rejections are logged with the client address and the reason only.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time

import httpx2
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

from . import api, config

log = logging.getLogger("tml.mcp.auth")

_cache: dict[str, tuple[float, dict]] = {}   # sha256(token) -> (expires_at, {username, role})
_MAX_CACHE = 1024


class ApiUnavailable(Exception):
    pass


def bearer(header_value: str | None) -> str | None:
    if not header_value:
        return None
    scheme, _, token = header_value.partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token or " " in token or len(token) > 512:
        return None
    return token


async def resolve(token: str) -> dict | None:
    """{username, role} for a valid token, None for an unknown one. Raises ApiUnavailable."""
    key = hashlib.sha256(token.encode()).hexdigest()
    hit = _cache.get(key)
    now = time.monotonic()
    if hit and hit[0] > now:
        return hit[1]
    try:
        me = await api.whoami(token)
    except (httpx2.HTTPError, ValueError) as exc:
        raise ApiUnavailable from exc
    if me is None:
        _cache.pop(key, None)
        return None
    if len(_cache) >= _MAX_CACHE:
        _cache.clear()
    _cache[key] = (now + config.MCP_AUTH_CACHE_SECONDS, me)
    return me


async def caller(ctx: Context) -> tuple[str, dict]:
    """The caller's token and {username, role}. The middleware has already checked it; this reads the cache."""
    token = bearer((ctx.headers or {}).get("authorization"))
    try:
        me = await resolve(token) if token else None
    except ApiUnavailable:
        raise ToolError("the Team Model Locker API is unreachable; try again shortly")
    if me is None:
        raise ToolError("401 unauthorized: the bearer token is missing or invalid")
    return token, me


def _header(scope, name: bytes) -> str | None:
    for key, value in scope.get("headers", []):
        if key.lower() == name:
            return value.decode("latin-1")
    return None


async def _reply(send, status: int, message: str, extra: list | None = None) -> None:
    body = json.dumps({"error": message}).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": status, "headers": headers + (extra or [])})
    await send({"type": "http.response.body", "body": body})


def protect(app):
    """ASGI middleware: /healthz is open (container health check); everything else needs a valid bearer."""
    async def wrapped(scope, receive, send):
        if scope["type"] != "http":
            await app(scope, receive, send)
            return
        if scope["path"] == "/healthz":
            body = b'{"status":"ok"}'
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": body})
            return
        client = (scope.get("client") or ("?", 0))[0]
        forwarded = _header(scope, b"x-forwarded-for")
        if forwarded:
            client = forwarded.split(",")[0].strip()
        token = bearer(_header(scope, b"authorization"))
        if token is None:
            reason = "missing" if _header(scope, b"authorization") is None else "malformed"
            log.warning("mcp_auth outcome=denied reason=%s_token client=%s path=%s", reason, client, scope["path"])
            await _reply(send, 401, "unauthorized: send Authorization: Bearer <token>",
                         [(b"www-authenticate", b'Bearer realm="team-model-locker"')])
            return
        try:
            me = await resolve(token)
        except ApiUnavailable:
            log.error("mcp_auth outcome=error reason=api_unreachable client=%s", client)
            await _reply(send, 503, "the Team Model Locker API is unreachable; try again shortly")
            return
        if me is None:
            log.warning("mcp_auth outcome=denied reason=invalid_token client=%s path=%s", client, scope["path"])
            await _reply(send, 401, "unauthorized: the bearer token is invalid",
                         [(b"www-authenticate", b'Bearer realm="team-model-locker", error="invalid_token"')])
            return
        scope.setdefault("state", {})["user"] = me
        await app(scope, receive, send)
    wrapped.inner = app   # tests run the inner app's lifespan
    return wrapped
