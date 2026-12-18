"""CLI entry point: python -m agent "Find the latest version of dataset sentiment-reviews, rank its runs by F1 and promote the winner"

The caller's bearer token comes from TML_TOKEN (never a command-line argument, which would land in shell history).
Write tools ask for confirmation on the terminal; --yes pre-approves them for a scripted demo.
"""
import argparse
import asyncio
import json
import logging
import os
import sys

from . import config
from .core import AgentAuthError, run_agent


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m agent", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", help="what the agent should do, in plain language")
    parser.add_argument("--yes", action="store_true", help="approve write tools without asking")
    parser.add_argument("--json", action="store_true", help="print the full result (answer + step trace) as JSON")
    args = parser.parse_args()

    token = os.getenv("TML_TOKEN")
    if not token:
        print("Set TML_TOKEN to your Team Model Locker bearer token.", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    async def confirm(tool: str, tool_args: dict) -> bool:
        if args.yes:
            return True
        reply = await asyncio.to_thread(input, f"\nAllow write tool {tool} with {json.dumps(tool_args)}? [y/N] ")
        return reply.strip().lower() in ("y", "yes")

    try:
        result = asyncio.run(run_agent(args.task, token, confirm=confirm))
    except AgentAuthError:
        print(f"The MCP server at {config.MCP_URL} rejected TML_TOKEN (401).", file=sys.stderr)
        return 1
    if args.json:
        from dataclasses import asdict
        print(json.dumps(asdict(result), indent=2, default=str))
    else:
        for s in result.steps:
            print(f"  step {s.n}: {s.tool}({json.dumps(s.arguments)}) -> {'ok' if s.ok else 'ERROR'}")
        print("\n" + result.answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
