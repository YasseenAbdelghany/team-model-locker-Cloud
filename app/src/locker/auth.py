"""Bearer-token authentication (minimal version needed by APP-02a).

APP-00 (#15, Muhammed) owns this module: user seeding from SEED_*_TOKEN, GET /me and the full role checks.
If APP-00 merges first, keep its implementation and drop this file from the PR; the routers only rely on
`get_current_user` returning a dict with `id`, `username` and `role`, and on `require_role`.
Tokens are compared by SHA-256 hash; the plain token is never stored or logged.
"""
import hashlib

import psycopg
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import get_conn

_bearer = HTTPBearer(auto_error=False)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                 conn: psycopg.Connection = Depends(get_conn)) -> dict:
    if creds is None:
        raise _unauthorized("missing bearer token")
    user = conn.execute("SELECT id, username, role FROM users WHERE token_hash = %s",
                        (hash_token(creds.credentials),)).fetchone()
    if user is None:
        raise _unauthorized("invalid bearer token")
    return user


def require_role(role: str):
    def check(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] != role:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"{role} role required")
        return user
    return check
