"""Workflow 2, part 1: record a training run on two exact artifact versions, read and list runs.

Rules (contract v1.0, APP-02a #20):
- every endpoint needs a bearer token; created_by is the authenticated user
- the dataset version must be a committed `dataset`, the checkpoint version a committed `checkpoint`,
  otherwise 409 and nothing is stored
- at least one metric; names match METRIC_NAME_RE; values are finite numbers
"""
import math
import re
from datetime import datetime
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator

from ..auth import get_current_user
from ..db import get_conn

router = APIRouter(prefix="/runs", tags=["runs"], dependencies=[Depends(get_current_user)])

METRIC_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


class RunCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    dataset_version_id: UUID
    checkpoint_version_id: UUID
    metrics: dict[str, float] = Field(min_length=1, max_length=50)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be blank")
        return v.strip()

    @field_validator("metrics")
    @classmethod
    def _check_metrics(cls, v: dict[str, float]) -> dict[str, float]:
        for key, value in v.items():
            if not METRIC_NAME_RE.fullmatch(key):
                raise ValueError(f"metric name {key!r} must match {METRIC_NAME_RE.pattern}")
            if not math.isfinite(value):
                raise ValueError(f"metric {key!r} must be a finite number")
        return v


class VersionRef(BaseModel):
    id: UUID
    artifact: str
    version: int
    s3_version_id: str | None


class RunOut(BaseModel):
    id: UUID
    name: str
    dataset_version: VersionRef
    checkpoint_version: VersionRef
    metrics: dict[str, float]
    created_by: str | None
    created_at: datetime


def _check_version(conn: psycopg.Connection, version_id: UUID, expected_kind: str) -> None:
    """404 if unknown; 409 if not committed or of the wrong kind. FOR SHARE blocks a concurrent status change."""
    row = conn.execute(
        "SELECT v.status, a.kind FROM artifact_versions v JOIN artifacts a ON a.id = v.artifact_id "
        "WHERE v.id = %s FOR SHARE OF v", (version_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{expected_kind} version {version_id} not found")
    if row["kind"] != expected_kind:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"version {version_id} is a {row['kind']}, expected a {expected_kind}")
    if row["status"] != "committed":
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"{expected_kind} version {version_id} is {row['status']}, only committed versions can be used")


RUN_SELECT = """
SELECT r.id, r.name, r.created_at, u.username AS created_by,
       dv.id AS d_id, da.name AS d_artifact, dv.version_number AS d_version, dv.s3_version_id AS d_s3,
       cv.id AS c_id, ca.name AS c_artifact, cv.version_number AS c_version, cv.s3_version_id AS c_s3,
       COALESCE((SELECT jsonb_object_agg(m.metric_name, m.value) FROM run_metrics m WHERE m.run_id = r.id),
                '{}'::jsonb) AS metrics
FROM runs r
JOIN artifact_versions dv ON dv.id = r.dataset_version_id    JOIN artifacts da ON da.id = dv.artifact_id
JOIN artifact_versions cv ON cv.id = r.checkpoint_version_id JOIN artifacts ca ON ca.id = cv.artifact_id
LEFT JOIN users u ON u.id = r.created_by
"""


def row_to_run(row: dict) -> RunOut:
    return RunOut(
        id=row["id"], name=row["name"], created_by=row["created_by"], created_at=row["created_at"],
        metrics=row["metrics"],
        dataset_version=VersionRef(id=row["d_id"], artifact=row["d_artifact"], version=row["d_version"],
                                   s3_version_id=row["d_s3"]),
        checkpoint_version=VersionRef(id=row["c_id"], artifact=row["c_artifact"], version=row["c_version"],
                                      s3_version_id=row["c_s3"]),
    )


def fetch_run(conn: psycopg.Connection, run_id: UUID) -> RunOut | None:
    row = conn.execute(RUN_SELECT + " WHERE r.id = %s", (run_id,)).fetchone()
    return row_to_run(row) if row else None


@router.post("", status_code=status.HTTP_201_CREATED, response_model=RunOut)
def create_run(body: RunCreate, conn: psycopg.Connection = Depends(get_conn),
               user: dict = Depends(get_current_user)) -> RunOut:
    _check_version(conn, body.dataset_version_id, "dataset")
    _check_version(conn, body.checkpoint_version_id, "checkpoint")
    run_id = conn.execute(
        "INSERT INTO runs (name, dataset_version_id, checkpoint_version_id, created_by) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (body.name, body.dataset_version_id, body.checkpoint_version_id, user["id"])).fetchone()["id"]
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO run_metrics (run_id, metric_name, value) VALUES (%s, %s, %s)",
                        [(run_id, k, v) for k, v in body.metrics.items()])
    run = fetch_run(conn, run_id)
    assert run is not None
    return run


@router.get("", response_model=list[RunOut])
def list_runs(dataset_version_id: UUID | None = None,
              limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
              conn: psycopg.Connection = Depends(get_conn)) -> list[RunOut]:
    """Newest first. With dataset_version_id, only runs on that exact dataset version (uses runs_dataset_version_idx)."""
    sql, params = RUN_SELECT, []
    if dataset_version_id is not None:
        sql += " WHERE r.dataset_version_id = %s"
        params.append(dataset_version_id)
    sql += " ORDER BY r.created_at DESC, r.id LIMIT %s OFFSET %s"
    params += [limit, offset]
    return [row_to_run(r) for r in conn.execute(sql, params).fetchall()]


@router.get("/{run_id}", response_model=RunOut)
def get_run(run_id: UUID, conn: psycopg.Connection = Depends(get_conn)) -> RunOut:
    run = fetch_run(conn, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"run {run_id} not found")
    return run
