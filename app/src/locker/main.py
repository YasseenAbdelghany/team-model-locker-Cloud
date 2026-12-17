"""Team Model Locker API entry point.

Start command (used by the Dockerfile and Compose):
    uvicorn locker.main:app --host 0.0.0.0 --port 8000
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import config, db
from .routers import runs

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.open_pool()
    yield
    db.close_pool()


app = FastAPI(title="Team Model Locker", version="1.0.0", lifespan=lifespan)
app.include_router(runs.router)


@app.get("/health", tags=["health"])
def health():
    """200 after a successful SELECT 1, 503 when the database is unreachable."""
    try:
        with db.connection() as conn:
            conn.execute("SELECT 1")
    except Exception:  # noqa: BLE001 - any database failure means "not healthy"
        return JSONResponse(status_code=503, content={"status": "unavailable", "detail": "database unreachable"})
    return {"status": "ok"}
