"""Exercise the stdio transport from a local MCP client."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    config = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).with_name("server.py"))]
    )
    async with stdio_client(config) as streams, ClientSession(*streams) as client:
        await client.initialize()
        names = {tool.name for tool in (await client.list_tools()).tools}
        assert names == {"knowledge_search", "knowledge_get_mapping", "lab_evidence"}
        result = await client.call_tool("lab_evidence", {"case": "boundary"})
        assert not result.isError
        assert "HoldItem" in json.dumps(result.model_dump(mode="json"))
        invalid = await client.call_tool("lab_evidence", {"case": "../other"})
        assert invalid.isError
        print("MCP smoke passed")


asyncio.run(main())
