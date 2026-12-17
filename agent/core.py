"""In-app agent (BONUS-01a, #24): a tool-calling loop whose tools come from our MCP server at runtime.

Nothing here knows a tool name. Each run:
  1. connects to the MCP server over Streamable HTTP with the *caller's own* bearer token, so every tool call
     runs as that user and the agent can never do more than the user could;
  2. discovers the tools with tools/list (all pages) and hands their names, descriptions and JSON schemas to the LLM;
  3. loops: the LLM picks a tool -> we call it through MCP -> the result goes back -> repeat, until a final
     answer, AGENT_MAX_STEPS model turns, or AGENT_TIMEOUT_SECONDS.
Write tools (any tool not annotated readOnlyHint=true) run only after `confirm(tool, args)` returns True.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.types import PaginatedRequestParams

from . import config
from .llm import make_llm

log = logging.getLogger("tml.agent")

MAX_RESULT_CHARS = 20_000
SECRET_KEYS = ("token", "password", "secret", "key", "authorization")

Confirm = Callable[[str, dict], Awaitable[bool]]


class AgentAuthError(Exception):
    """The MCP server rejected the caller's token (HTTP 401)."""


@dataclass
class Step:
    n: int
    tool: str
    arguments: dict
    ok: bool
    result: Any


@dataclass
class AgentResult:
    answer: str
    steps: list[Step] = field(default_factory=list)
    tools_discovered: list[str] = field(default_factory=list)
    model: str = ""
    stopped_reason: str = "completed"   # completed | max_steps | timeout


async def deny_writes(tool: str, args: dict) -> bool:
    """Default confirmation: never run a write tool without an explicit yes from a person."""
    return False


def redact(args: dict) -> dict:
    """Arguments safe to log: values of secret-looking keys are masked."""
    return {k: ("***" if any(s in k.lower() for s in SECRET_KEYS) else v) for k, v in args.items()}


def _is_write(tool: dict) -> bool:
    ann = tool.get("annotations")
    return not (ann is not None and ann.read_only_hint is True)


def _result_payload(result) -> tuple[bool, Any, str]:
    """(ok, value for the trace, text for the LLM) from an MCP CallToolResult."""
    ok = not getattr(result, "is_error", False)
    structured = getattr(result, "structured_content", None)
    texts = [c.text for c in (getattr(result, "content", None) or []) if getattr(c, "type", "") == "text"]
    text = json.dumps(structured, default=str) if structured is not None else "\n".join(texts)
    value = structured
    if value is None:
        try:
            value = json.loads(text)
        except ValueError:
            value = text
    if len(text) > MAX_RESULT_CHARS:
        text = text[:MAX_RESULT_CHARS] + f"\n[result cut at {MAX_RESULT_CHARS} characters]"
    return ok, value, text


async def discover_tools(session: ClientSession) -> list[dict]:
    tools, cursor = [], None
    while True:
        page = await session.list_tools(params=None if cursor is None else PaginatedRequestParams(cursor=cursor))
        tools += [{"name": t.name, "description": t.description or "", "input_schema": t.input_schema,
                   "annotations": t.annotations} for t in page.tools]
        cursor = page.next_cursor
        if not cursor:
            return tools


async def run_agent(task: str, user_token: str, confirm: Confirm = deny_writes, llm_factory=make_llm,
                    mcp_url: str | None = None) -> AgentResult:
    statuses: list[int] = []   # the MCP client hides HTTP 401 inside a generic error, so watch raw responses

    async def remember_status(response: httpx2.Response) -> None:
        statuses.append(response.status_code)

    try:
        http = create_mcp_http_client(headers={"Authorization": f"Bearer {user_token}"})
        http.event_hooks["response"].append(remember_status)
        async with http:
            async with streamable_http_client(mcp_url or config.MCP_URL, http_client=http) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await _loop(session, task, confirm, llm_factory)
    except BaseException:  # noqa: BLE001 - transport errors arrive wrapped in exception groups
        if 401 in statuses:
            raise AgentAuthError("MCP server rejected the token") from None
        raise


async def _loop(session: ClientSession, task: str, confirm: Confirm, llm_factory) -> AgentResult:
    tools = await discover_tools(session)
    by_name = {t["name"]: t for t in tools}
    out = AgentResult(answer="", tools_discovered=list(by_name), model=config.LLM_MODEL)
    log.info("agent run: %d tools discovered: %s", len(tools), ", ".join(by_name))
    llm = llm_factory(tools, task)
    try:
        async with asyncio.timeout(config.AGENT_TIMEOUT_SECONDS):
            for _ in range(config.AGENT_MAX_STEPS):
                answer, calls = await llm.next()
                if not calls:
                    out.answer = answer or ""
                    return out
                results = []
                for call_id, name, args in calls:
                    tool = by_name.get(name)
                    if tool is None:   # the model may only use what the server advertised
                        ok, value, text = False, f"unknown tool {name}", f"unknown tool {name}"
                    elif _is_write(tool) and not await confirm(name, args):
                        ok, value, text = False, "declined by user", "The user declined this write action."
                    else:
                        ok, value, text = _result_payload(await session.call_tool(name, args))
                    out.steps.append(Step(n=len(out.steps) + 1, tool=name, arguments=redact(args), ok=ok, result=value))
                    log.info("step %d: tool=%s args=%s ok=%s", len(out.steps), name, redact(args), ok)
                    results.append((call_id, text, ok))
                llm.add_results(results)
    except TimeoutError:
        out.answer = f"Stopped after {config.AGENT_TIMEOUT_SECONDS:.0f} s without a final answer."
        out.stopped_reason = "timeout"
        return out
    out.answer = f"Stopped after {config.AGENT_MAX_STEPS} model turns without a final answer."
    out.stopped_reason = "max_steps"
    return out
