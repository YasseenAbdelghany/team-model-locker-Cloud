"""POST /runs and GET /runs/{id} (B-01)."""
import uuid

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
