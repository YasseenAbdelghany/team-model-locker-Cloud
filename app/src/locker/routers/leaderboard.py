"""Workflow 2, part 2: leaderboard per dataset version and lead-only release promotion (APP-02b #21).

- The leaderboard only ranks runs on the EXACT dataset version asked for, so a higher score on another
  dataset version can never win. Ties are broken by the earlier run.
- POST /releases needs the lead role; a member gets 403 and nothing is stored. The release copies the run's
  checkpoint version, so the handed-in model stays pinned to one exact S3 object version.
"""
import logging
from datetime import datetime
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from ..auth import get_current_user, require_role
from ..db import get_conn
from .runs import METRIC_NAME_RE, VersionRef

log = logging.getLogger(__name__)
router = APIRouter(tags=["leaderboard"], dependencies=[Depends(get_current_user)])


class LeaderboardRow(BaseModel):
    rank: int
    run_id: UUID
    run_name: str
    metric: str
    value: float
    checkpoint_version: VersionRef
    created_by: str | None
    created_at: datetime


class Leaderboard(BaseModel):
    dataset_version: VersionRef
    metric: str
    order: Literal["asc", "desc"]
    runs: list[LeaderboardRow]


class ReleaseCreate(BaseModel):
    run_id: UUID
    note: str | None = Field(default=None, max_length=500)


class ReleaseOut(BaseModel):
    id: UUID
    run_id: UUID
    run_name: str
    dataset_version: VersionRef
    checkpoint_version: VersionRef
    metrics: dict[str, float]
    promoted_by: str
    note: str | None
    promoted_at: datetime


def _dataset_version(conn: psycopg.Connection, version_id: UUID) -> VersionRef:
    row = conn.execute("SELECT v.id, a.name AS artifact, v.version_number AS version, v.s3_version_id "
                       "FROM artifact_versions v JOIN artifacts a ON a.id = v.artifact_id "
                       "WHERE v.id = %s AND a.kind = 'dataset'", (version_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"dataset version {version_id} not found")
    return VersionRef(**row)


@router.get("/leaderboard", response_model=Leaderboard)
def leaderboard(dataset_version_id: UUID, metric: str = "f1", order: Literal["asc", "desc"] = "desc",
                limit: int = Query(10, ge=1, le=100), conn: psycopg.Connection = Depends(get_conn)) -> Leaderboard:
    if not METRIC_NAME_RE.fullmatch(metric):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"metric must match {METRIC_NAME_RE.pattern}")
    dataset = _dataset_version(conn, dataset_version_id)
    direction = "DESC" if order == "desc" else "ASC"  # from a Literal, never from free text
    rows = conn.execute(f"""
        SELECT RANK() OVER (ORDER BY m.value {direction}) AS rank,
               r.id AS run_id, r.name AS run_name, m.value, r.created_at, u.username AS created_by,
               cv.id AS c_id, ca.name AS c_artifact, cv.version_number AS c_version, cv.s3_version_id AS c_s3
        FROM runs r
        JOIN run_metrics m        ON m.run_id = r.id AND m.metric_name = %s
        JOIN artifact_versions cv ON cv.id = r.checkpoint_version_id
        JOIN artifacts ca         ON ca.id = cv.artifact_id
        LEFT JOIN users u         ON u.id = r.created_by
        WHERE r.dataset_version_id = %s
        ORDER BY m.value {direction}, r.created_at, r.id
        LIMIT %s""", (metric, dataset_version_id, limit)).fetchall()
    return Leaderboard(dataset_version=dataset, metric=metric, order=order, runs=[
        LeaderboardRow(rank=r["rank"], run_id=r["run_id"], run_name=r["run_name"], metric=metric, value=r["value"],
                       created_by=r["created_by"], created_at=r["created_at"],
                       checkpoint_version=VersionRef(id=r["c_id"], artifact=r["c_artifact"],
                                                     version=r["c_version"], s3_version_id=r["c_s3"]))
        for r in rows])


RELEASE_SELECT = """
SELECT rel.id, rel.run_id, r.name AS run_name, rel.note, rel.promoted_at, pu.username AS promoted_by,
       dv.id AS d_id, da.name AS d_artifact, dv.version_number AS d_version, dv.s3_version_id AS d_s3,
       cv.id AS c_id, ca.name AS c_artifact, cv.version_number AS c_version, cv.s3_version_id AS c_s3,
       COALESCE((SELECT jsonb_object_agg(m.metric_name, m.value) FROM run_metrics m WHERE m.run_id = r.id),
                '{}'::jsonb) AS metrics
FROM releases rel
JOIN runs r               ON r.id = rel.run_id
JOIN users pu             ON pu.id = rel.promoted_by
JOIN artifact_versions dv ON dv.id = r.dataset_version_id      JOIN artifacts da ON da.id = dv.artifact_id
JOIN artifact_versions cv ON cv.id = rel.checkpoint_version_id JOIN artifacts ca ON ca.id = cv.artifact_id
"""


def _release(row: dict) -> ReleaseOut:
    return ReleaseOut(
        id=row["id"], run_id=row["run_id"], run_name=row["run_name"], note=row["note"],
        promoted_at=row["promoted_at"], promoted_by=row["promoted_by"], metrics=row["metrics"],
        dataset_version=VersionRef(id=row["d_id"], artifact=row["d_artifact"], version=row["d_version"],
                                   s3_version_id=row["d_s3"]),
        checkpoint_version=VersionRef(id=row["c_id"], artifact=row["c_artifact"], version=row["c_version"],
                                      s3_version_id=row["c_s3"]))


@router.post("/releases", status_code=status.HTTP_201_CREATED, response_model=ReleaseOut,
             responses={403: {"description": "Only a lead can promote a release"}})
def promote(body: ReleaseCreate, conn: psycopg.Connection = Depends(get_conn),
            lead: dict = Depends(require_role("lead"))) -> ReleaseOut:
    run = conn.execute("SELECT r.checkpoint_version_id, v.status FROM runs r "
                       "JOIN artifact_versions v ON v.id = r.checkpoint_version_id WHERE r.id = %s FOR SHARE OF v",
                       (body.run_id,)).fetchone()
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"run {body.run_id} not found")
    if run["status"] != "committed":
        raise HTTPException(status.HTTP_409_CONFLICT, "the run's checkpoint version is no longer committed")
    release_id = conn.execute(
        "INSERT INTO releases (run_id, checkpoint_version_id, promoted_by, note) VALUES (%s, %s, %s, %s) RETURNING id",
        (body.run_id, run["checkpoint_version_id"], lead["id"], body.note)).fetchone()["id"]
    log.info("run %s promoted to release %s by %s", body.run_id, release_id, lead["username"])
    return _release(conn.execute(RELEASE_SELECT + " WHERE rel.id = %s", (release_id,)).fetchone())


@router.get("/releases", response_model=list[ReleaseOut])
def releases(limit: int = Query(20, ge=1, le=100), conn: psycopg.Connection = Depends(get_conn)) -> list[ReleaseOut]:
    """Newest first: the first item is the current release."""
    rows = conn.execute(RELEASE_SELECT + " ORDER BY rel.promoted_at DESC, rel.id LIMIT %s", (limit,)).fetchall()
    return [_release(r) for r in rows]
