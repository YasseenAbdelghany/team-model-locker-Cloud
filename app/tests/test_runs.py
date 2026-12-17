"""POST /runs and GET /runs/{id} (B-01)."""
import uuid
from pathlib import Path

from conftest import CHECKPOINT_V1, DATASET_V1, add_version

RUN = {"name": "baseline", "dataset_version_id": DATASET_V1, "checkpoint_version_id": CHECKPOINT_V1,
       "metrics": {"f1": 0.91, "accuracy": 0.93}}


def run_count(sql) -> int:
    return sql.execute("SELECT count(*) AS n FROM runs").fetchone()["n"]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_read_back(client, sql):
    created = client.post("/runs", json=RUN)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["metrics"] == RUN["metrics"]
    assert body["dataset_version"] == {"id": DATASET_V1, "artifact": "sentiment-reviews", "version": 1,
                                       "s3_version_id": "SIMULATED-dataset-v1"}
    assert body["checkpoint_version"]["artifact"] == "distilbert-sentiment"

    fetched = client.get(f"/runs/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == body

    # The row and its metrics are really in PostgreSQL.
    rows = sql.execute("SELECT metric_name, value FROM run_metrics WHERE run_id = %s ORDER BY metric_name",
                       (body["id"],)).fetchall()
    assert rows == [{"metric_name": "accuracy", "value": 0.93}, {"metric_name": "f1", "value": 0.91}]


def test_unknown_version_is_404_and_not_stored(client, sql):
    r = client.post("/runs", json={**RUN, "dataset_version_id": str(uuid.uuid4())})
    assert r.status_code == 404
    assert run_count(sql) == 0


def test_pending_version_is_409_and_not_stored(client, sql):
    pending = add_version(sql, "dataset", "pending")
    r = client.post("/runs", json={**RUN, "dataset_version_id": pending})
    assert r.status_code == 409
    assert run_count(sql) == 0


def test_wrong_kind_is_409_and_not_stored(client, sql):
    # The checkpoint version used as the dataset, and the other way round.
    r = client.post("/runs", json={**RUN, "dataset_version_id": CHECKPOINT_V1, "checkpoint_version_id": DATASET_V1})
    assert r.status_code == 409
    assert run_count(sql) == 0


def test_bad_input_is_422(client, sql):
    assert client.post("/runs", json={**RUN, "metrics": {}}).status_code == 422
    assert client.post("/runs", json={**RUN, "dataset_version_id": "not-a-uuid"}).status_code == 422
    assert client.post("/runs", json={k: v for k, v in RUN.items() if k != "name"}).status_code == 422
    assert run_count(sql) == 0


def test_get_unknown_run_is_404(client):
    assert client.get(f"/runs/{uuid.uuid4()}").status_code == 404


# ---------------------------------------------------------------- APP-02a (#20)
import math  # noqa: E402

import pytest  # noqa: E402


def test_requires_bearer_token(anon):
    r = anon.post("/runs", json=RUN)
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    assert anon.get("/runs").status_code == 401
    assert anon.get("/runs", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert anon.get("/health").status_code == 200  # health stays public for the Docker health check


def test_created_by_is_the_caller(client):
    assert client.post("/runs", json=RUN).json()["created_by"] == "member-demo"


@pytest.mark.parametrize("state", ["pending", "failed"])
@pytest.mark.parametrize("kind", ["dataset", "checkpoint"])
def test_uncommitted_versions_are_409(client, sql, state, kind):
    version = add_version(sql, kind, state)
    field = f"{kind}_version_id"
    r = client.post("/runs", json={**RUN, field: version})
    assert r.status_code == 409, r.text
    assert run_count(sql) == 0


def test_dataset_as_checkpoint_is_409(client, sql):
    other_dataset = add_version(sql, "dataset", "committed")
    assert client.post("/runs", json={**RUN, "checkpoint_version_id": other_dataset}).status_code == 409
    assert run_count(sql) == 0


@pytest.mark.parametrize("metrics", [
    {"F1": 0.9},                 # uppercase
    {"1f": 0.9},                 # starts with a digit
    {"f-1": 0.9},                # bad character
    {"a" * 33: 0.9},             # too long
    {"f1": "high"},              # not a number
])
def test_invalid_metrics_are_422(client, sql, metrics):
    assert client.post("/runs", json={**RUN, "metrics": metrics}).status_code == 422
    assert run_count(sql) == 0


@pytest.mark.parametrize("raw", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_metrics_are_422(client, sql, raw):
    body = ('{"name": "x", "dataset_version_id": "%s", "checkpoint_version_id": "%s", "metrics": {"f1": %s}}'
            % (DATASET_V1, CHECKPOINT_V1, raw))
    r = client.post("/runs", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 422, r.text
    assert run_count(sql) == 0


def test_list_filters_by_dataset_version(client, sql):
    other_dataset = add_version(sql, "dataset", "committed")
    on_v1 = client.post("/runs", json=RUN).json()["id"]
    client.post("/runs", json={**RUN, "dataset_version_id": other_dataset})
    listed = client.get("/runs", params={"dataset_version_id": DATASET_V1}).json()
    assert [r["id"] for r in listed] == [on_v1]
    assert len(client.get("/runs").json()) == 2


def test_list_paging_bounds(client):
    for i in range(3):
        client.post("/runs", json={**RUN, "name": f"run-{i}"})
    assert [r["name"] for r in client.get("/runs", params={"limit": 2}).json()] == ["run-2", "run-1"]
    assert [r["name"] for r in client.get("/runs", params={"limit": 2, "offset": 2}).json()] == ["run-0"]
    assert client.get("/runs", params={"limit": 101}).status_code == 422
    assert client.get("/runs", params={"limit": 0}).status_code == 422
    assert client.get("/runs", params={"offset": -1}).status_code == 422


def test_indexes_exist(sql):
    names = {r["indexname"] for r in sql.execute("SELECT indexname FROM pg_indexes").fetchall()}
    assert {"runs_dataset_version_idx", "run_metrics_name_value_idx"} <= names


def test_trace_query_returns_exact_s3_versions(client, sql):
    run_id = client.post("/runs", json=RUN).json()["id"]
    trace = (Path(__file__).resolve().parents[2] / "db" / "queries" / "trace.sql").read_text()
    # psql variables -> psycopg parameters
    trace = trace.replace(":run_id", "%(run_id)s").replace(":release_id", "%(release_id)s")
    rows = sql.execute(trace, {"run_id": run_id, "release_id": None}).fetchall()
    assert {r["metric_name"]: r["value"] for r in rows} == RUN["metrics"]
    assert {(r["dataset_s3_version_id"], r["checkpoint_s3_version_id"]) for r in rows} == {
        ("SIMULATED-dataset-v1", "SIMULATED-checkpoint-v1")}
    assert not math.isnan(rows[0]["value"])
