"""Authentication, roles and demo-user seeding (APP-00 #15)."""
from conftest import LEAD_TOKEN

from locker import auth, config, db


def test_health_needs_no_token(anon):
    assert anon.get("/health").status_code == 200


def test_missing_and_wrong_token_are_401(anon):
    r = anon.get("/me")
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    assert anon.get("/me", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_me_returns_user_and_role(client, anon):
    assert client.get("/me").json() == {"username": "member-demo", "role": "member"}
    assert anon.get("/me", headers={"Authorization": f"Bearer {LEAD_TOKEN}"}).json() == \
        {"username": "lead-demo", "role": "lead"}


def test_seed_creates_then_rotates_a_user_and_stores_only_the_hash(anon, sql, monkeypatch):
    monkeypatch.setattr(auth, "DEMO_USERS", (("seed-check", "member", "SEED_MEMBER_TOKEN"),))
    try:
        monkeypatch.setattr(config, "SEED_MEMBER_TOKEN", "first-token")
        auth.seed_demo_users()
        assert anon.get("/me", headers={"Authorization": "Bearer first-token"}).json()["username"] == "seed-check"

        monkeypatch.setattr(config, "SEED_MEMBER_TOKEN", "rotated-token")
        auth.seed_demo_users()  # same user, new token: the old one stops working
        assert anon.get("/me", headers={"Authorization": "Bearer first-token"}).status_code == 401
        assert anon.get("/me", headers={"Authorization": "Bearer rotated-token"}).status_code == 200

        stored = sql.execute("SELECT token_hash FROM users WHERE username = 'seed-check'").fetchone()["token_hash"]
        assert stored == auth.hash_token("rotated-token") and "rotated-token" not in stored
    finally:
        with db.connection() as conn:
            conn.execute("DELETE FROM users WHERE username = 'seed-check'")


def test_empty_seed_token_is_skipped(sql, monkeypatch):
    monkeypatch.setattr(auth, "DEMO_USERS", (("seed-empty", "member", "SEED_MEMBER_TOKEN"),))
    monkeypatch.setattr(config, "SEED_MEMBER_TOKEN", "")
    auth.seed_demo_users()
    assert sql.execute("SELECT 1 FROM users WHERE username = 'seed-empty'").fetchone() is None
