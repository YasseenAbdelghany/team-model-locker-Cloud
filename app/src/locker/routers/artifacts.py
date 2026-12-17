"""Workflow 1: upload, verify and retrieve an exact artifact version (APP-01b #18).

Lifecycle (contract v1.0):
  POST /artifact-versions             -> pending record + presigned PUT URL (the bytes go straight to S3)
  POST /artifact-versions/{id}/commit -> verify the exact S3 version, size and SHA-256 -> committed | failed
Only committed versions can be downloaded, restored or used in a run. A failed version stays in the history.
"""
import logging
import re
from datetime import datetime
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from .. import config
from ..auth import get_current_user
from ..db import get_conn
from ..services import storage

log = logging.getLogger(__name__)
router = APIRouter(tags=["artifacts"], dependencies=[Depends(get_current_user)])

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")
Kind = Literal["dataset", "checkpoint"]


class VersionCreate(BaseModel):
    kind: Kind
    name: str
    filename: str
    size_bytes: int = Field(gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not NAME_RE.fullmatch(v):
            raise ValueError("name: letters, digits, '.', '_' or '-', at most 100 characters")
        return v

    @field_validator("filename")
    @classmethod
    def _filename(cls, v: str) -> str:
        if not FILENAME_RE.fullmatch(v) or ".." in v:
            raise ValueError("filename: letters, digits, '.', '_' or '-', no path, at most 200 characters")
        return v

    @field_validator("size_bytes")
    @classmethod
    def _size(cls, v: int) -> int:
        if v > config.MAX_UPLOAD_BYTES:
            raise ValueError(f"size_bytes above the MVP limit of {config.MAX_UPLOAD_BYTES} bytes")
        return v


class Commit(BaseModel):
    s3_version_id: str = Field(min_length=1, max_length=1024,
                               description="The x-amz-version-id header returned by the S3 PUT")


class VersionOut(BaseModel):
    id: UUID
    artifact_id: UUID
    artifact: str
    kind: Kind
    version: int
    filename: str
    s3_key: str
    s3_version_id: str | None
    size_bytes: int
    sha256: str
    status: Literal["pending", "committed", "failed"]
    failure_reason: str | None
    restored_from_version_id: UUID | None
    created_by: str | None
    created_at: datetime
    committed_at: datetime | None


class UploadOut(VersionOut):
    upload_url: str
    expires_in: int


class DownloadOut(BaseModel):
    version: VersionOut
    download_url: str
    expires_in: int


class ArtifactOut(BaseModel):
    id: UUID
    kind: Kind
    name: str
    versions: int
    latest_committed_version: int | None
    created_at: datetime


VERSION_SELECT = """
SELECT v.id, v.artifact_id, a.name AS artifact, a.kind, v.version_number AS version, v.filename, v.s3_key,
       v.s3_version_id, v.size_bytes, v.sha256, v.status, v.failure_reason, v.restored_from_version_id,
       u.username AS created_by, v.created_at, v.committed_at
FROM artifact_versions v JOIN artifacts a ON a.id = v.artifact_id LEFT JOIN users u ON u.id = v.created_by
"""


def _fetch(conn: psycopg.Connection, version_id: UUID, lock: bool = False) -> dict:
    row = conn.execute(VERSION_SELECT + " WHERE v.id = %s" + (" FOR UPDATE OF v" if lock else ""),
                       (version_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"artifact version {version_id} not found")
    return row


def _require_committed(row: dict) -> None:
    if row["status"] != "committed":
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"version {row['id']} is {row['status']}; only committed versions can be used")


def _require_s3() -> None:
    if not config.S3_BUCKET:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "S3 is not configured (S3_BUCKET)")


def _next_version(conn: psycopg.Connection, artifact_id: UUID) -> int:
    conn.execute("SELECT id FROM artifacts WHERE id = %s FOR UPDATE", (artifact_id,))  # serialise numbering
    return conn.execute("SELECT COALESCE(MAX(version_number), 0) + 1 AS n FROM artifact_versions "
                        "WHERE artifact_id = %s", (artifact_id,)).fetchone()["n"]


@router.post("/artifact-versions", status_code=status.HTTP_201_CREATED, response_model=UploadOut)
def create_version(body: VersionCreate, conn: psycopg.Connection = Depends(get_conn),
                   user: dict = Depends(get_current_user)) -> UploadOut:
    """Register a pending version and return a presigned PUT URL for the file bytes."""
    _require_s3()
    artifact_id = conn.execute(
        "INSERT INTO artifacts (kind, name) VALUES (%s, %s) "
        "ON CONFLICT (kind, name) DO UPDATE SET name = EXCLUDED.name RETURNING id",
        (body.kind, body.name)).fetchone()["id"]
    number = _next_version(conn, artifact_id)
    key = storage.object_key(body.kind, str(artifact_id), body.filename)
    version_id = conn.execute(
        "INSERT INTO artifact_versions (artifact_id, version_number, filename, s3_key, size_bytes, sha256, "
        "created_by) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (artifact_id, number, body.filename, key, body.size_bytes, body.sha256, user["id"])).fetchone()["id"]
    url = storage.presign_upload(key, config.PRESIGN_EXPIRY_SECONDS)
    return UploadOut(**_fetch(conn, version_id), upload_url=url, expires_in=config.PRESIGN_EXPIRY_SECONDS)


@router.post("/artifact-versions/{version_id}/commit", response_model=VersionOut,
             responses={409: {"description": "Verification failed; the version is now failed"}})
def commit_version(version_id: UUID, body: Commit, conn: psycopg.Connection = Depends(get_conn)):
    """Verify the exact S3 version (exists, size, SHA-256). Idempotent for a committed version."""
    _require_s3()
    row = _fetch(conn, version_id, lock=True)
    if row["status"] == "committed":
        return VersionOut(**row)
    if row["status"] == "failed":
        raise HTTPException(status.HTTP_409_CONFLICT, f"version {version_id} already failed: {row['failure_reason']}")

    result = storage.verify_version(row["s3_key"], body.s3_version_id, row["size_bytes"], row["sha256"])
    if result.ok:
        conn.execute("UPDATE artifact_versions SET status = 'committed', s3_version_id = %s, committed_at = now() "
                     "WHERE id = %s", (body.s3_version_id, version_id))
        log.info("artifact version %s committed (S3 version %s)", version_id, body.s3_version_id)
        return VersionOut(**_fetch(conn, version_id))

    # Return instead of raising, so the 'failed' state is committed to the database.
    conn.execute("UPDATE artifact_versions SET status = 'failed', failure_reason = %s WHERE id = %s",
                 (result.reason, version_id))
    log.warning("artifact version %s failed verification: %s", version_id, result.reason)
    failed = VersionOut(**_fetch(conn, version_id))
    return JSONResponse(status_code=status.HTTP_409_CONFLICT,
                        content={"detail": f"verification failed: {result.reason}",
                                 "version": failed.model_dump(mode="json")})


@router.get("/artifact-versions/{version_id}", response_model=VersionOut)
def get_version(version_id: UUID, conn: psycopg.Connection = Depends(get_conn)) -> VersionOut:
    return VersionOut(**_fetch(conn, version_id))


@router.get("/artifact-versions/{version_id}/download", response_model=DownloadOut)
def download_version(version_id: UUID, conn: psycopg.Connection = Depends(get_conn)) -> DownloadOut:
    """15-minute presigned GET for this exact S3 version."""
    _require_s3()
    row = _fetch(conn, version_id)
    _require_committed(row)
    url = storage.presign_download(row["s3_key"], row["s3_version_id"], row["filename"],
                                   config.PRESIGN_EXPIRY_SECONDS)
    return DownloadOut(version=VersionOut(**row), download_url=url, expires_in=config.PRESIGN_EXPIRY_SECONDS)


@router.post("/artifact-versions/{version_id}/restore", status_code=status.HTTP_201_CREATED,
             response_model=VersionOut)
def restore_version(version_id: UUID, conn: psycopg.Connection = Depends(get_conn),
                    user: dict = Depends(get_current_user)) -> VersionOut:
    """Copy that exact S3 version to a new latest version. Every older version stays in the history."""
    _require_s3()
    old = _fetch(conn, version_id)
    _require_committed(old)
    number = _next_version(conn, old["artifact_id"])
    new_s3_version = storage.restore_version(old["s3_key"], old["s3_version_id"])
    new_id = conn.execute(
        "INSERT INTO artifact_versions (artifact_id, version_number, filename, s3_key, s3_version_id, size_bytes, "
        "sha256, status, restored_from_version_id, created_by, committed_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, 'committed', %s, %s, now()) RETURNING id",
        (old["artifact_id"], number, old["filename"], old["s3_key"], new_s3_version, old["size_bytes"],
         old["sha256"], version_id, user["id"])).fetchone()["id"]
    log.info("artifact version %s restored as %s (S3 version %s)", version_id, new_id, new_s3_version)
    return VersionOut(**_fetch(conn, new_id))


@router.get("/artifacts", response_model=list[ArtifactOut])
def list_artifacts(kind: Kind | None = None, conn: psycopg.Connection = Depends(get_conn)) -> list[ArtifactOut]:
    sql = """SELECT a.id, a.kind, a.name, a.created_at, count(v.id) AS versions,
                    max(v.version_number) FILTER (WHERE v.status = 'committed') AS latest_committed_version
             FROM artifacts a LEFT JOIN artifact_versions v ON v.artifact_id = a.id"""
    params: list = []
    if kind:
        sql += " WHERE a.kind = %s"
        params.append(kind)
    sql += " GROUP BY a.id ORDER BY a.kind, a.name"
    return [ArtifactOut(**r) for r in conn.execute(sql, params).fetchall()]


@router.get("/artifacts/{artifact_id}/versions", response_model=list[VersionOut])
def artifact_history(artifact_id: UUID, limit: int = Query(50, ge=1, le=200),
                     conn: psycopg.Connection = Depends(get_conn)) -> list[VersionOut]:
    """Version history, newest first, including failed versions."""
    if conn.execute("SELECT 1 FROM artifacts WHERE id = %s", (artifact_id,)).fetchone() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"artifact {artifact_id} not found")
    rows = conn.execute(VERSION_SELECT + " WHERE v.artifact_id = %s ORDER BY v.version_number DESC LIMIT %s",
                        (artifact_id, limit)).fetchall()
    return [VersionOut(**r) for r in rows]
