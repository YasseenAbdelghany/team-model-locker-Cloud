"""Settings, read from environment variables only. No credentials live in code."""
import os


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"environment variable {name} is required (see .env.example)")
    return value


DATABASE_URL: str = _required("DATABASE_URL")
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "info").upper()
