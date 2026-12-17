"""Leaderboard per dataset version and lead-only promotion (APP-02b #21, verified for APP-02c #22)."""
import uuid

import pytest
from conftest import CHECKPOINT_V1, DATASET_V1, LEAD_TOKEN, add_version


@pytest.fixture
def lead(anon):
    anon.headers["Authorization"] = f"Bearer {LEAD_TOKEN}"
    yield anon


def make_run(client, name, f1, dataset=DATASET_V1):
    r = client.post("/runs", json={"name": name, "dataset_version_id": dataset,
                                   "checkpoint_version_id": CHECKPOINT_V1, "metrics": {"f1": f1, "accuracy": 0.5}})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_ranking_only_counts_runs_on_that_dataset_version(client, sql):
    other_dataset = add_version(sql, "dataset", "committed")
    low, high = make_run(client, "low", 0.80), make_run(client, "high", 0.90)
    make_run(client, "best-but-other-data", 0.99, dataset=other_dataset)

    board = client.get(f"/leaderboard?dataset_version_id={DATASET_V1}&metric=f1").json()
    assert [(row["rank"], row["run_id"]) for row in board["runs"]] == [(1, high), (2, low)]
    assert board["dataset_version"]["id"] == DATASET_V1
    assert board["runs"][0]["checkpoint_version"]["id"] == CHECKPOINT_V1


def test_ascending_order_and_ties(client):
    a, b = make_run(client, "a", 0.7), make_run(client, "b", 0.7)
    board = client.get(f"/leaderboard?dataset_version_id={DATASET_V1}&metric=f1&order=asc").json()["runs"]
    assert [r["run_id"] for r in board] == [a, b] and board[0]["rank"] == board[1]["rank"] == 1


def test_leaderboard_errors(client):
    assert client.get(f"/leaderboard?dataset_version_id={uuid.uuid4()}").status_code == 404
    assert client.get(f"/leaderboard?dataset_version_id={CHECKPOINT_V1}").status_code == 404   # not a dataset
    assert client.get(f"/leaderboard?dataset_version_id={DATASET_V1}&metric=F1;drop").status_code == 422
    assert client.get(f"/leaderboard?dataset_version_id={DATASET_V1}").json()["runs"] == []
    assert client.get(f"/leaderboard?dataset_version_id={DATASET_V1}",
                      headers={"Authorization": ""}).status_code == 401


def test_member_cannot_promote_and_nothing_is_stored(client, sql):
    run = make_run(client, "candidate", 0.9)
    r = client.post("/releases", json={"run_id": run})
    assert r.status_code == 403
    assert sql.execute("SELECT count(*) AS n FROM releases").fetchone()["n"] == 0


def test_lead_promotes_the_exact_checkpoint_version(client, lead):
    run = make_run(client, "winner", 0.95)
    r = lead.post("/releases", json={"run_id": run, "note": "handed in"})
    assert r.status_code == 201, r.text
    rel = r.json()
    assert (rel["run_id"], rel["promoted_by"], rel["note"]) == (run, "lead-demo", "handed in")
    assert rel["checkpoint_version"]["id"] == CHECKPOINT_V1
    assert rel["checkpoint_version"]["s3_version_id"] == "SIMULATED-checkpoint-v1"
    assert rel["metrics"]["f1"] == 0.95
    assert client.get("/releases").json()[0]["id"] == rel["id"]            # newest release is current


def test_promoting_an_unknown_run_is_404(lead):
    assert lead.post("/releases", json={"run_id": str(uuid.uuid4())}).status_code == 404
