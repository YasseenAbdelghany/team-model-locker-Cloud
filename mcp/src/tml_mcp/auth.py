"""Who is calling (BONUS-01b #25). Hardened in BONUS-01c #26."""
from __future__ import annotations

import json

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

from . import api


def bearer(header_value: str | None) -> str | None:
    if not header_value:
        return None
    scheme, _, token = header_value.partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


async def caller(ctx: Context) -> tuple[str, dict]:
    """The caller's token and {username, role}, resolved with GET /me on the API."""
    token = bearer((ctx.headers or {}).get("authorization"))
    me = await api.whoami(token) if token else None
    if me is None:
        raise ToolError("401 unauthorized: the bearer token is missing or invalid")
    return token, me


def protect(app):
    """ASGI wrapper. Adds an unauthenticated /healthz for the container health check."""
    async def wrapped(scope, receive, send):
        if scope["type"] == "http" and scope["path"] == "/healthz":
            body = json.dumps({"status": "ok"}).encode()
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": body})
            return
        await app(scope, receive, send)
    return wrapped
