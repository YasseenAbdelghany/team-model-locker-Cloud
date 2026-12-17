"""PostgreSQL access with psycopg 3 and plain SQL.

psycopg 3 + SQL was chosen over SQLAlchemy because the schema is owned by the SQL files in db/init/,
the queries are few and explicit, and a leaderboard query is easier to review as SQL than as ORM calls.
"""
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config

_pool: ConnectionPool | None = None


def open_pool() -> None:
    global _pool
    if _pool is None:
        # open=False + open(wait=False): the API starts even if the database is still booting;
        # /health reports 503 until it is reachable.
        _pool = ConnectionPool(config.DATABASE_URL, min_size=1, max_size=5, open=False,
                               kwargs={"row_factory": dict_row}, check=ConnectionPool.check_connection)
        _pool.open(wait=False)


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    """One transaction per block: committed on success, rolled back on any exception."""
    if _pool is None:
        open_pool()
    assert _pool is not None
    with _pool.connection(timeout=5) as conn:
        yield conn


def get_conn() -> Iterator[psycopg.Connection]:
    """FastAPI dependency."""
    with connection() as conn:
        yield conn
