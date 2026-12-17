"""Workflow 1 end to end against PostgreSQL and moto's in-memory S3 (APP-01 #16)."""
import hashlib
import os

import boto3
import pytest
from conftest import CHECKPOINT_V1
from moto import mock_aws

from locker import config
from locker.services import storage

BUCKET = "tml-artifacts-test"
V1 = b"id,text,label\n1,good,1\n"
V2 = b"id,text,label\n1,good,1\n2,bad,0\n"
TAMPERED = b"id,text,label\n1,evil,0\n"   # same size as V1, different bytes


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def s3(monkeypatch):
    os.environ.update(AWS_ACCESS_KEY_ID="testing", AWS_SECRET_ACCESS_KEY="testing")
    with mock_aws():
        monkeypatch.setattr(config, "S3_BUCKET", BUCKET)
        monkeypatch.setattr(storage, "_client", None)
        raw = boto3.client("s3", region_name="us-east-1")
        raw.create_bucket(Bucket=BUCKET)
        raw.put_bucket_versioning(Bucket=BUCKET, VersioningConfiguration={"Status": "Enabled"})
        yield raw


def upload(client, s3, data: bytes, declared: bytes | None = None, name="sentiment-reviews-test"):
    """Request an upload, PUT the bytes to S3 like a client would, commit with the returned VersionId."""
    declared = data if declared is None else declared
    r = client.post("/artifact-versions", json={"kind": "dataset", "name": name, "filename": "reviews.csv",
                                                "size_bytes": len(declared), "sha256": sha(declared)})
    assert r.status_code == 201, r.text
    pending = r.json()
    assert pending["status"] == "pending" and pending["upload_url"].startswith("https://")
    s3_version = s3.put_object(Bucket=BUCKET, Key=pending["s3_key"], Body=data)["VersionId"]
    return pending, client.post(f"/artifact-versions/{pending['id']}/commit", json={"s3_version_id": s3_version})


def test_upload_twice_gives_two_committed_versions_with_history(client, s3):
    p1, c1 = upload(client, s3, V1)
    p2, c2 = upload(client, s3, V2)
    assert c1.status_code == c2.status_code == 200
    assert (c1.json()["version"], c2.json()["version"]) == (1, 2)
    assert c1.json()["s3_key"] == c2.json()["s3_key"]                     # same key, S3 keeps both versions
    assert c1.json()["s3_version_id"] != c2.json()["s3_version_id"]

    history = client.get(f"/artifacts/{p1['artifact_id']}/versions").json()
    assert [v["version"] for v in history] == [2, 1]
    assert all(v["status"] == "committed" and v["created_by"] == "member-demo" for v in history)


def test_commit_is_idempotent(client, s3):
    pending, first = upload(client, s3, V1)
    again = client.post(f"/artifact-versions/{pending['id']}/commit", json={"s3_version_id": "anything"})
    assert again.status_code == 200 and again.json() == first.json()


def test_download_link_is_for_the_exact_old_version(client, s3):
    _, c1 = upload(client, s3, V1)
    upload(client, s3, V2)
    d = client.get(f"/artifact-versions/{c1.json()['id']}/download").json()
    assert d["expires_in"] == 900
    assert f"versionId={c1.json()['s3_version_id']}" in d["download_url"]


def test_restore_creates_a_new_version_and_keeps_history(client, s3):
    _, c1 = upload(client, s3, V1)
    upload(client, s3, V2)
    r = client.post(f"/artifact-versions/{c1.json()['id']}/restore")
    assert r.status_code == 201, r.text
    v3 = r.json()
    assert (v3["version"], v3["status"], v3["restored_from_version_id"]) == (3, "committed", c1.json()["id"])
    assert v3["sha256"] == sha(V1)
    assert s3.get_object(Bucket=BUCKET, Key=v3["s3_key"])["Body"].read() == V1
    assert len(client.get(f"/artifacts/{v3['artifact_id']}/versions").json()) == 3


def test_checksum_mismatch_marks_failed_and_blocks_runs(client, s3):
    assert len(TAMPERED) == len(V1)
    pending, commit = upload(client, s3, TAMPERED, declared=V1)   # same size, different bytes
    assert commit.status_code == 409
    assert "checksum mismatch" in commit.json()["detail"]
    stored = client.get(f"/artifact-versions/{pending['id']}").json()
    assert stored["status"] == "failed" and "checksum" in stored["failure_reason"]   # failure was persisted

    run = client.post("/runs", json={"name": "uses-failed", "dataset_version_id": pending["id"],
                                     "checkpoint_version_id": CHECKPOINT_V1, "metrics": {"f1": 0.5}})
    assert run.status_code == 409
    assert client.get(f"/artifact-versions/{pending['id']}/download").status_code == 409
    assert client.post(f"/artifact-versions/{pending['id']}/commit", json={"s3_version_id": "x"}).status_code == 409


def test_missing_s3_object_marks_failed(client, s3):
    r = client.post("/artifact-versions", json={"kind": "dataset", "name": "never-uploaded", "filename": "a.csv",
                                                "size_bytes": 3, "sha256": sha(b"abc")})
    commit = client.post(f"/artifact-versions/{r.json()['id']}/commit", json={"s3_version_id": "no-such-version"})
    assert commit.status_code == 409 and "not found" in commit.json()["detail"]


def test_input_validation(client, s3):
    base = {"kind": "dataset", "name": "ok", "filename": "a.csv", "size_bytes": 3, "sha256": sha(b"abc")}
    assert client.post("/artifact-versions", json={**base, "filename": "../etc/passwd"}).status_code == 422
    assert client.post("/artifact-versions", json={**base, "kind": "model"}).status_code == 422
    assert client.post("/artifact-versions", json={**base, "sha256": "XYZ"}).status_code == 422
    assert client.post("/artifact-versions", json={**base, "size_bytes": 0}).status_code == 422


def test_requires_a_token_and_a_configured_bucket(client, monkeypatch):
    assert client.get("/artifacts", headers={"Authorization": ""}).status_code == 401
    monkeypatch.setattr(config, "S3_BUCKET", "")
    r = client.post("/artifact-versions", json={"kind": "dataset", "name": "x", "filename": "a.csv",
                                                "size_bytes": 3, "sha256": sha(b"abc")})
    assert r.status_code == 503


def test_list_artifacts_by_kind(client, s3):
    upload(client, s3, V1)
    names = [a["name"] for a in client.get("/artifacts?kind=dataset").json()]
    assert "sentiment-reviews-test" in names and "distilbert-sentiment" not in names
