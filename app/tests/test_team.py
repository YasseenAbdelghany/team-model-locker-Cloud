"""Lead-only oversight endpoints: GET /team and GET /activity."""
from conftest import CHECKPOINT_V1, DATASET_V1, LEAD_TOKEN


def as_lead(anon):
    anon.headers["Authorization"] = f"Bearer {LEAD_TOKEN}"
    return anon


def test_team_and_activity_need_a_token(anon):
    assert anon.get("/team", headers={"Authorization": ""}).status_code == 401
    assert anon.get("/activity", headers={"Authorization": ""}).status_code == 401


def test_member_cannot_see_team_or_activity(client):
    assert client.get("/team").status_code == 403
    assert client.get("/activity").status_code == 403


def test_lead_sees_every_member_with_counts(client):
    run = client.post("/runs", json={"name": "team-count", "dataset_version_id": DATASET_V1,
                                     "checkpoint_version_id": CHECKPOINT_V1, "metrics": {"f1": 0.5}})
    assert run.status_code == 201
    lead = as_lead(client)
    rows = {r["username"]: r for r in lead.get("/team").json()}
    assert {"lead-demo", "member-demo"} <= set(rows)
    assert rows["lead-demo"]["role"] == "lead" and rows["member-demo"]["role"] == "member"
    assert rows["member-demo"]["runs_logged"] >= 1
    assert rows["member-demo"]["last_activity"] is not None


def test_activity_lists_the_latest_actions_newest_first(client):
    run = client.post("/runs", json={"name": "activity-check", "dataset_version_id": DATASET_V1,
                                     "checkpoint_version_id": CHECKPOINT_V1, "metrics": {"f1": 0.6}}).json()
    lead = as_lead(client)
    assert lead.post("/releases", json={"run_id": run["id"]}).status_code == 201
    feed = lead.get("/activity?limit=5").json()
    assert feed[0] == {**feed[0], "actor": "lead-demo", "action": "promoted release", "subject": "activity-check"}
    assert feed[1]["action"] == "logged run" and feed[1]["actor"] == "member-demo"
    assert [f["at"] for f in feed] == sorted((f["at"] for f in feed), reverse=True)
