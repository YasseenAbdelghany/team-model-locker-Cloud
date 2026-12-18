"""MCP server settings, from environment variables only. No secret has a default."""
import os


def _list(name: str, default: str = "") -> list[str]:
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


# The application API on the internal Compose network. The MCP server never talks to PostgreSQL.
API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000").rstrip("/")
API_TIMEOUT_SECONDS = float(os.getenv("API_TIMEOUT_SECONDS", "15"))
# Metric names rank_runs accepts (allow-list, issue #25). The API also checks the name pattern.
MCP_METRICS = _list("MCP_METRICS", "f1,accuracy,precision,recall,auc,loss")
# How long a token -> user lookup (GET /me) is cached, in seconds. Short, so a rotated token stops working fast.
MCP_AUTH_CACHE_SECONDS = float(os.getenv("MCP_AUTH_CACHE_SECONDS", "30"))
# Optional Host allow-list (DNS-rebinding protection), e.g. "54-1-2-3.sslip.io". Empty = off.
MCP_ALLOWED_HOSTS = _list("MCP_ALLOWED_HOSTS")
PORT = int(os.getenv("MCP_PORT", "8001"))
