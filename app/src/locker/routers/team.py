"""Lead-only oversight: what each team member contributed, and a recent activity log.

Members can upload, log runs and read every artifact, run and release. These two views are for the team lead,
who decides the release; a member gets 403 from require_role("lead"), the same check as POST /releases.
"""
from datetime import datetime
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from ..auth import require_role
from ..db import get_conn

router = APIRouter(tags=["team (lead only)"])


class TeamMember(BaseModel):
    username: str
    role: Literal["member", "lead"]
    versions_uploaded: int
    failed_uploads: int
    runs_logged: int
    releases_promoted: int
    last_activity: datetime | None


class Activity(BaseModel):
    at: datetime
    actor: str
    action: Literal["uploaded", "upload failed", "logged run", "promoted release"]
    subject: str


@router.get("/team", response_model=list[TeamMember])
def team(_: dict = Depends(require_role("lead")), conn: psycopg.Connection = Depends(get_conn)) -> list[TeamMember]:
    """Every user with their contribution counts and last activity. Lead only."""
    rows = conn.execute("""
        SELECT u.username, u.role,
               (SELECT count(*) FROM artifact_versions v WHERE v.created_by = u.id AND v.status <> 'failed') AS versions_uploaded,
               (SELECT count(*) FROM artifact_versions v WHERE v.created_by = u.id AND v.status = 'failed')  AS failed_uploads,
               (SELECT count(*) FROM runs r WHERE r.created_by = u.id)                                       AS runs_logged,
               (SELECT count(*) FROM releases l WHERE l.promoted_by = u.id)                                  AS releases_promoted,
               GREATEST((SELECT max(v.created_at) FROM artifact_versions v WHERE v.created_by = u.id),
                        (SELECT max(r.created_at) FROM runs r WHERE r.created_by = u.id),
                        (SELECT max(l.promoted_at) FROM releases l WHERE l.promoted_by = u.id))     AS last_activity
        FROM users u
        ORDER BY u.role = 'lead' DESC, u.username""").fetchall()
    return [TeamMember(**r) for r in rows]


@router.get("/activity", response_model=list[Activity])
def activity(limit: int = Query(20, ge=1, le=100), _: dict = Depends(require_role("lead")),
             conn: psycopg.Connection = Depends(get_conn)) -> list[Activity]:
    """The latest uploads, failed uploads, runs and promotions across the team, newest first. Lead only."""
    rows = conn.execute("""
        SELECT * FROM (
            SELECT v.created_at AS at, u.username AS actor,
                   CASE WHEN v.status = 'failed' THEN 'upload failed' ELSE 'uploaded' END AS action,
                   a.name || ' v' || v.version_number AS subject
            FROM artifact_versions v JOIN artifacts a ON a.id = v.artifact_id JOIN users u ON u.id = v.created_by
            UNION ALL
            SELECT r.created_at, u.username, 'logged run', r.name
            FROM runs r JOIN users u ON u.id = r.created_by
            UNION ALL
            SELECT l.promoted_at, u.username, 'promoted release', r.name
            FROM releases l JOIN runs r ON r.id = l.run_id JOIN users u ON u.id = l.promoted_by
        ) t
        ORDER BY at DESC
        LIMIT %s""", (limit,)).fetchall()
    return [Activity(**r) for r in rows]
