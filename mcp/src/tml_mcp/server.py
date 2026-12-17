"""Team Model Locker MCP server (BONUS-01b #25): typed tools over the application API.

Streamable HTTP at /mcp on an internal port (8001). Caddy publishes it as https://<domain>/mcp.
Every tool calls the API at http://api:8000 with the caller's own bearer token; this service has no
database credentials and is not on the database network.
"""
from __future__ import annotations

import logging
from typing import Annotated, Any
from uuid import UUID

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field

from . import api, config
from .auth import caller, protect

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

READ = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)

server = MCPServer(
    name="team-model-locker",
    title="Team Model Locker",
    version="1.0.0",
    instructions=(
        "Tools over one ML team's versioned datasets, model checkpoints and training runs. Every call runs as the "
        "user whose bearer token was sent. Typical flow: list_dataset_versions -> rank_runs on the newest committed "
        "dataset version -> get_run -> promote_release (lead only)."),
)

DatasetName = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$",
                                   description="Dataset artifact name, e.g. sentiment-reviews")]
Note = Annotated[str, Field(min_length=1, max_length=500, description="Why this run is the release (shown in history)")]


def _metric(metric: str) -> str:
    if metric not in config.MCP_METRICS:
        raise ToolError(f"invalid input: metric must be one of {', '.join(config.MCP_METRICS)}")
    return metric


@server.tool(annotations=READ)
async def whoami(ctx: Context) -> dict[str, Any]:
    """Show the username and role (member or lead) this token acts as. Only a lead can promote a release."""
    token, me = await caller(ctx)
    api.Outcome("whoami", me["username"]).write()
    return me


@server.tool(annotations=READ)
async def list_dataset_versions(ctx: Context, dataset_name: DatasetName) -> dict[str, Any]:
    """List every version of one dataset, newest first, with its version id, number, status (committed,
    pending or failed), file name, size and uploader. Use a committed version's id with rank_runs."""
    token, me = await caller(ctx)
    out = api.Outcome("list_dataset_versions", me["username"])
    try:
        datasets = await api.request(token, "GET", "/artifacts", params={"kind": "dataset"}, outcome=out)
        match = next((d for d in datasets if d["name"] == dataset_name), None)
        if match is None:
            names = ", ".join(d["name"] for d in datasets) or "none"
            raise ToolError(f"404 not found: no dataset named {dataset_name!r} (datasets: {names})")
        versions = await api.request(token, "GET", f"/artifacts/{match['id']}/versions", outcome=out)
        keep = ("id", "version", "status", "filename", "size_bytes", "created_by", "created_at", "committed_at")
        rows = [{k: v.get(k) for k in keep} for v in versions]
        latest = next((v for v in rows if v["status"] == "committed"), None)
        return {"dataset": dataset_name, "artifact_id": match["id"], "latest_committed": latest, "versions": rows}
    except ToolError:
        if out.status == "ok":
            out.status = "error"
        raise
    finally:
        out.write()


@server.tool(annotations=READ)
async def rank_runs(
    ctx: Context,
    dataset_version_id: Annotated[UUID, Field(description="Id of ONE dataset version (from list_dataset_versions)")],
    metric: Annotated[str, Field(description="Metric to rank by, highest first", max_length=32)] = "f1",
    limit: Annotated[int, Field(ge=1, le=20, description="How many runs to return")] = 5,
) -> dict[str, Any]:
    """Rank the training runs on exactly one dataset version by a metric, best first. Each row has the run id,
    run name, score and the checkpoint version it produced. Runs on other dataset versions never appear."""
    token, me = await caller(ctx)
    out = api.Outcome("rank_runs", me["username"])
    try:
        params = {"dataset_version_id": str(dataset_version_id), "metric": _metric(metric), "limit": limit}
        return await api.request(token, "GET", "/leaderboard", params=params, outcome=out)
    except ToolError:
        if out.status == "ok":
            out.status = "error"
        raise
    finally:
        out.write()


@server.tool(annotations=READ)
async def get_run(ctx: Context, run_id: Annotated[UUID, Field(description="Run id, e.g. from rank_runs")]) -> dict[str, Any]:
    """Show one training run: its name, metrics, creator and the exact dataset and checkpoint versions it used."""
    token, me = await caller(ctx)
    out = api.Outcome("get_run", me["username"])
    try:
        return await api.request(token, "GET", f"/runs/{run_id}", outcome=out)
    except ToolError:
        if out.status == "ok":
            out.status = "error"
        raise
    finally:
        out.write()


@server.tool(annotations=WRITE)
async def promote_release(ctx: Context, run_id: Annotated[UUID, Field(description="Run whose checkpoint becomes the release")],
                          note: Note) -> dict[str, Any]:
    """Promote a run's checkpoint version to the team's release (write, lead role only; a member gets 403).
    The release stays pinned to that exact checkpoint version. Only call this when the user asked for it."""
    token, me = await caller(ctx)
    out = api.Outcome("promote_release", me["username"])
    try:
        return await api.request(token, "POST", "/releases", body={"run_id": str(run_id), "note": note}, outcome=out)
    except ToolError:
        if out.status == "ok":
            out.status = "error"
        raise
    finally:
        out.write()


def build_app():
    security = (TransportSecuritySettings(enable_dns_rebinding_protection=True,
                                          allowed_hosts=config.MCP_ALLOWED_HOSTS
                                          + [f"{h}:*" for h in config.MCP_ALLOWED_HOSTS],
                                          allowed_origins=[f"https://{h}" for h in config.MCP_ALLOWED_HOSTS])
                if config.MCP_ALLOWED_HOSTS else TransportSecuritySettings(enable_dns_rebinding_protection=False))
    # Stateless + JSON responses: every POST stands alone, so Caddy needs no sticky sessions and the token is
    # checked on every request.
    inner = server.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True,
                                       transport_security=security, host="0.0.0.0")
    return protect(inner)


app = build_app()
