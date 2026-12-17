"""S3 service tests against moto's in-memory S3 (APP-01a #17). No AWS account or network needed.

    cd app && pytest tests_unit
"""
import hashlib
import os
import urllib.parse

os.environ.setdefault("DATABASE_URL", "postgresql://unused@127.0.0.1:1/unused")  # config needs it at import
os.environ.update(AWS_ACCESS_KEY_ID="testing", AWS_SECRET_ACCESS_KEY="testing", AWS_DEFAULT_REGION="us-east-1")

import boto3  # noqa: E402
import pytest  # noqa: E402
from moto import mock_aws  # noqa: E402

from locker import config  # noqa: E402
from locker.services import storage  # noqa: E402

BUCKET = "tml-artifacts-test"
KEY = storage.object_key("dataset", "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "reviews.csv")
V1 = b"id,text,label\n1,good,1\n"
V2 = b"id,text,label\n1,good,1\n2,bad,0\n"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def s3(monkeypatch):
    with mock_aws():
        monkeypatch.setattr(config, "S3_BUCKET", BUCKET)
        monkeypatch.setattr(storage, "_client", None)
        raw = boto3.client("s3", region_name="us-east-1")
        raw.create_bucket(Bucket=BUCKET)
        raw.put_bucket_versioning(Bucket=BUCKET, VersioningConfiguration={"Status": "Enabled"})
        yield raw


def put(raw, data: bytes) -> str:
    return raw.put_object(Bucket=BUCKET, Key=KEY, Body=data)["VersionId"]


def test_key_layout_keeps_one_key_per_artifact_file():
    assert KEY == "artifacts/dataset/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa/reviews.csv"


def test_same_key_twice_keeps_both_versions(s3):
    v1, v2 = put(s3, V1), put(s3, V2)
    assert v1 != v2
    versions = s3.list_object_versions(Bucket=BUCKET, Prefix=KEY)["Versions"]
    assert {v["VersionId"] for v in versions} == {v1, v2}


def test_verify_accepts_the_declared_file(s3):
    v1 = put(s3, V1)
    assert storage.verify_version(KEY, v1, len(V1), sha(V1)).ok


def test_verify_checks_the_exact_version_not_the_latest(s3):
    v1 = put(s3, V1)
    put(s3, V2)  # a newer upload must not make v1 look different
    assert storage.verify_version(KEY, v1, len(V1), sha(V1)).ok


def test_verify_rejects_wrong_size_checksum_and_missing_version(s3):
    v1 = put(s3, V1)
    assert "size mismatch" in storage.verify_version(KEY, v1, len(V1) + 1, sha(V1)).reason
    assert "checksum mismatch" in storage.verify_version(KEY, v1, len(V1), sha(V2)).reason
    assert "not found" in storage.verify_version(KEY, "does-not-exist", len(V1), sha(V1)).reason


def test_download_url_targets_the_exact_version(s3):
    v1 = put(s3, V1)
    url = storage.presign_download(KEY, v1, "reviews.csv", 900)
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert query["versionId"] == [v1]
    assert query["X-Amz-Expires"] == ["900"]
    assert "reviews.csv" in query["response-content-disposition"][0]


def test_upload_url_is_a_signed_put_for_the_key(s3):
    url = storage.presign_upload(KEY, 900)
    parsed = urllib.parse.urlparse(url)
    assert parsed.path.endswith(KEY)
    assert "X-Amz-Signature" in urllib.parse.parse_qs(parsed.query)


def test_restore_copies_old_version_on_top_and_keeps_history(s3):
    v1, v2 = put(s3, V1), put(s3, V2)
    v3 = storage.restore_version(KEY, v1)
    assert v3 not in (v1, v2)
    assert s3.get_object(Bucket=BUCKET, Key=KEY)["Body"].read() == V1  # latest is v1's bytes again
    versions = {v["VersionId"] for v in s3.list_object_versions(Bucket=BUCKET, Prefix=KEY)["Versions"]}
    assert {v1, v2, v3} <= versions                                     # nothing was lost


def test_missing_bucket_configuration_is_reported(monkeypatch):
    monkeypatch.setattr(config, "S3_BUCKET", "")
    with pytest.raises(RuntimeError, match="S3_BUCKET"):
        storage.bucket()
