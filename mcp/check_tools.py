"""Small MCP client to check the server before deployment (BONUS-01b #25).

    pip install -r mcp/requirements.txt
    export TML_TOKEN=<your bearer token>            # never on the command line
    python mcp/check_tools.py https://<domain>/mcp [dataset-name]
Lists the tools with their schemas, then calls whoami and list_dataset_versions.
"""
import asyncio
import json
import os
import sys

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main(url: str, dataset: str) -> int:
    token = os.environ.get("TML_TOKEN")
    if not token:
        print("Set TML_TOKEN first.", file=sys.stderr)
        return 2
    verify = os.getenv("TML_INSECURE") != "1"           # 1 only for https://localhost with Caddy's local CA
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, verify=verify, timeout=30) as http:
        async with streamable_http_client(url, http_client=http) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                for tool in (await session.list_tools()).tools:
                    kind = "read" if tool.annotations and tool.annotations.read_only_hint else "write"
                    print(f"{tool.name} ({kind}): {json.dumps(tool.input_schema.get('properties', {}))}")
                for name, args in (("whoami", {}), ("list_dataset_versions", {"dataset_name": dataset})):
                    result = await session.call_tool(name, args)
                    text = "\n".join(c.text for c in result.content if c.type == "text")
                    print(f"\n{name} -> {'ERROR ' if result.is_error else ''}{text[:600]}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "sentiment-reviews")))
