"""Team Model Locker API entry point.

Start command (used by the Dockerfile and Compose):
    uvicorn locker.main:app --host 0.0.0.0 --port 8000
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from . import auth, config, db
from .routers import artifacts, leaderboard, runs, team

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.open_pool()
    auth.seed_demo_users()
    yield
    db.close_pool()


app = FastAPI(title="Team Model Locker", version="1.0.0", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(runs.router)
app.include_router(artifacts.router)
app.include_router(leaderboard.router)
app.include_router(team.router)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """422 like FastAPI's default, without echoing the rejected input.

    The default body repeats the input, and a rejected NaN or infinity metric cannot be encoded as JSON,
    which turned a 422 into a 500. Dropping the input also keeps request data out of error responses.
    """
    errors = [{k: v for k, v in e.items() if k not in ("input", "ctx")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


DASHBOARD = Path(__file__).parent / "static" / "index.html"
# The page talks only to this API, plus S3 for the direct upload of Workflow 1 (presigned PUT). No external scripts.
DASHBOARD_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'self' https://*.amazonaws.com http://localhost:* http://127.0.0.1:*; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",
}


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    """The web dashboard: both workflows over this API, signed in with the same bearer token."""
    return FileResponse(DASHBOARD, media_type="text/html", headers=DASHBOARD_HEADERS)


@app.get("/health", tags=["health"])
def health():
    """200 after a successful SELECT 1, 503 when the database is unreachable."""
    try:
        with db.connection() as conn:
            conn.execute("SELECT 1")
    except Exception:  # noqa: BLE001 - any database failure means "not healthy"
        return JSONResponse(status_code=503, content={"status": "unavailable", "detail": "database unreachable"})
    return {"status": "ok"}
