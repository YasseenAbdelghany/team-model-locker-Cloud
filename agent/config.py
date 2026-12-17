"""Agent settings, from environment variables only. The provider key is never in Git or in logs."""
import os

MCP_URL = os.getenv("MCP_URL", "https://localhost/mcp")              # local Caddy; https://<domain>/mcp on EC2
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")                # anthropic | openai_compat
LLM_MODEL = os.getenv("LLM_MODEL", "claude-opus-5-5")
LLM_EFFORT = os.getenv("LLM_EFFORT", "medium")                       # anthropic only: low | medium | high | xhigh | max
LLM_API_KEY = os.getenv("LLM_API_KEY", "")                           # anthropic: falls back to the SDK's own lookup
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")                         # openai_compat only (free tier or local model)
AGENT_MAX_STEPS = int(os.getenv("AGENT_MAX_STEPS", "8"))
AGENT_TIMEOUT_SECONDS = float(os.getenv("AGENT_TIMEOUT_SECONDS", "180"))
