"""Bearer-token authentication and roles (APP-00 #15).

Every endpoint except /health needs `Authorization: Bearer <token>`. A token maps to exactly one user with
the role `member` or `lead`. Tokens are compared by SHA-256 hash; the plain token is never stored or logged.
Demo users are created at start-up from SEED_LEAD_TOKEN and SEED_MEMBER_TOKEN (see .env.example).
"""
import hashlib
import logging

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from . import config, db
from .db import get_conn

log = logging.getLogger(__name__)
_bearer = HTTPBearer(auto_error=False)
router = APIRouter(tags=["auth"])

DEMO_USERS = (("lead-demo", "lead", "SEED_LEAD_TOKEN"), ("member-demo", "member", "SEED_MEMBER_TOKEN"))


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


class Me(BaseModel):
    username: str
    role: str


@router.get("/me", response_model=Me)
def me(user: dict = Depends(get_current_user)) -> Me:
    """Who the token belongs to. The bonus MCP server uses this to resolve a caller."""
    return Me(username=user["username"], role=user["role"])


def seed_demo_users() -> None:
    """Create or update lead-demo and member-demo from the SEED_* tokens. Skipped for an empty token."""
    try:
        with db.connection() as conn:
            for username, role, env_name in DEMO_USERS:
                token = getattr(config, env_name)
                if not token:
                    log.warning("%s is empty: demo user %s not seeded", env_name, username)
                    continue
                conn.execute(
                    "INSERT INTO users (username, role, token_hash) VALUES (%s, %s, %s) "
                    "ON CONFLICT (username) DO UPDATE SET role = EXCLUDED.role, token_hash = EXCLUDED.token_hash",
                    (username, role, hash_token(token)))
        log.info("demo users seeded")
    except Exception:  # noqa: BLE001 - the API still starts; /health reports the database state
        log.exception("could not seed demo users (database not reachable yet?)")
