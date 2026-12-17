"""Tests run against a real PostgreSQL 16, in a throw-away database built from db/init/*.sql.

    export TEST_ADMIN_URL=postgresql://postgres@localhost:5432/postgres   # any role allowed to CREATE DATABASE
    pytest
Without TEST_ADMIN_URL the tests are skipped, never run against a real database.
"""
import os
import uuid
from pathlib import Path

import psycopg
import pytest

ADMIN_URL = os.getenv("TEST_ADMIN_URL")
INIT_DIR = Path(__file__).resolve().parents[2] / "db" / "init"

if not ADMIN_URL:
    pytest.skip("set TEST_ADMIN_URL to run the database tests", allow_module_level=True)

DB_NAME = f"tml_test_{uuid.uuid4().hex[:8]}"
TEST_URL = psycopg.conninfo.make_conninfo(ADMIN_URL, dbname=DB_NAME)
os.environ["DATABASE_URL"] = TEST_URL  # must be set before locker.config is imported

DATASET_V1 = "11111111-1111-1111-1111-111111111111"
CHECKPOINT_V1 = "22222222-2222-2222-2222-222222222222"


@pytest.fixture(scope="session", autouse=True)
def database():
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{DB_NAME}"')
    try:
        with psycopg.connect(TEST_URL, autocommit=True) as conn:
            for sql_file in sorted(INIT_DIR.glob("*.sql")):
                conn.execute(sql_file.read_text())
        yield TEST_URL
    finally:
        from locker import db
        db.close_pool()
        with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{DB_NAME}" WITH (FORCE)')


@pytest.fixture(autouse=True)
def clean_runs(database):
    yield
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("TRUNCATE releases, run_metrics, runs CASCADE")
        conn.execute("DELETE FROM artifact_versions WHERE id NOT IN (%s, %s)", (DATASET_V1, CHECKPOINT_V1))
        conn.execute("DELETE FROM artifacts WHERE kind || name NOT IN ('datasetsentiment-reviews', "
                     "'checkpointdistilbert-sentiment')")


@pytest.fixture
def sql(database):
    """Direct database access, to check what was (not) stored and to add test versions."""
    with psycopg.connect(database, autocommit=True, row_factory=psycopg.rows.dict_row) as conn:
        yield conn


MEMBER_TOKEN = "test-member-token"   # test-only values, never used outside this throw-away database
LEAD_TOKEN = "test-lead-token"


@pytest.fixture(scope="session", autouse=True)
def users(database):
    from locker.auth import hash_token
    with psycopg.connect(database, autocommit=True) as conn:
        for name, role, token in [("member-demo", "member", MEMBER_TOKEN), ("lead-demo", "lead", LEAD_TOKEN)]:
            conn.execute("INSERT INTO users (username, role, token_hash) VALUES (%s, %s, %s)",
                         (name, role, hash_token(token)))


@pytest.fixture
def anon(database):
    """Client without a token."""
    from fastapi.testclient import TestClient
    from locker.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client(anon):
    """Client authenticated as member-demo."""
    anon.headers["Authorization"] = f"Bearer {MEMBER_TOKEN}"
    yield anon


def add_version(conn, kind: str, status: str, name: str | None = None) -> str:
    """Create one more artifact version (new artifact) in the given state; returns its id."""
    art = conn.execute("INSERT INTO artifacts (kind, name) VALUES (%s, %s) RETURNING id",
                       (kind, name or f"test-{uuid.uuid4().hex[:6]}")).fetchone()["id"]
    committed = status == "committed"
    return str(conn.execute(
        "INSERT INTO artifact_versions (artifact_id, version_number, filename, s3_key, s3_version_id, size_bytes, "
        "sha256, status, committed_at) VALUES (%s, 1, 'f.bin', 'k', %s, 1, %s, %s, %s) RETURNING id",
        (art, "SIMULATED-test" if committed else None, "c" * 64, status,
         "now" if committed else None)).fetchone()["id"])
