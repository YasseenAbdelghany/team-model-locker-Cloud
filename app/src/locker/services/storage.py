"""Every S3 call the application makes (APP-01a #17).

Credentials come from the default boto3 chain: the LabRole instance profile on EC2 (through IMDSv2),
~/.aws/credentials locally. No access keys are configured or stored by the application.

Key layout (contract v1.0): artifacts/<kind>/<artifact_id>/<filename>. Uploading the same filename for the
same artifact again writes the same key, so S3 versioning keeps every version.

Checksum strategy: the client sends the SHA-256 it computed; after the upload the API streams that exact
object version back and hashes it. Simple and reliable for the MVP's small files, and the client only needs
a plain HTTP PUT (no extra signed headers).
"""
import hashlib
from dataclasses import dataclass

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from .. import config

_client = None


def client():
    global _client
    if _client is None:
        _client = boto3.client(
            "s3", region_name=config.AWS_REGION, endpoint_url=config.S3_ENDPOINT_URL,
            config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"},
                          request_checksum_calculation="when_required",
                          response_checksum_validation="when_required"))
    return _client


def bucket() -> str:
    if not config.S3_BUCKET:
        raise RuntimeError("S3_BUCKET is not configured")
    return config.S3_BUCKET


def object_key(kind: str, artifact_id: str, filename: str) -> str:
    return f"artifacts/{kind}/{artifact_id}/{filename}"


def presign_upload(key: str, expires: int) -> str:
    """URL for one plain HTTP PUT of the file bytes, valid for `expires` seconds."""
    return client().generate_presigned_url("put_object", Params={"Bucket": bucket(), "Key": key},
                                           ExpiresIn=expires)


def presign_download(key: str, version_id: str, filename: str, expires: int) -> str:
    """URL that returns exactly this S3 object version, valid for `expires` seconds."""
    return client().generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket(), "Key": key, "VersionId": version_id,
                "ResponseContentDisposition": f'attachment; filename="{filename}"'},
        ExpiresIn=expires)


@dataclass
class Verification:
    ok: bool
    reason: str | None = None


def verify_version(key: str, version_id: str, size: int, sha256_hex: str) -> Verification:
    """The exact S3 version must exist with the expected size and SHA-256."""
    try:
        head = client().head_object(Bucket=bucket(), Key=key, VersionId=version_id)
    except ClientError as exc:
        if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") in (400, 404):
            return Verification(False, "object version not found in S3")
        raise
    if head["ContentLength"] != size:
        return Verification(False, f"size mismatch: expected {size} bytes, S3 has {head['ContentLength']}")
    body = client().get_object(Bucket=bucket(), Key=key, VersionId=version_id)["Body"]
    digest = hashlib.sha256()
    for chunk in iter(lambda: body.read(1024 * 1024), b""):
        digest.update(chunk)
    if digest.hexdigest() != sha256_hex:
        return Verification(False, "checksum mismatch: the uploaded bytes are not the declared file")
    return Verification(True)


def restore_version(key: str, version_id: str) -> str:
    """Copy an old version on top of the key. History is kept; returns the new VersionId."""
    resp = client().copy_object(Bucket=bucket(), Key=key,
                                CopySource={"Bucket": bucket(), "Key": key, "VersionId": version_id})
    return resp["VersionId"]
