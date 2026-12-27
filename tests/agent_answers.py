"""Start the MCP server with the command given, the way an app does, and check that it answers."""

import asyncio
import os
import sys

from mcp import Client, StdioServerParameters


async def main():
    started = StdioServerParameters(command=sys.argv[1], args=sys.argv[2:], env=dict(os.environ))
    async with Client(started) as client:
        names = [tool.name for tool in (await client.list_tools()).tools]
    print(names)
    assert "save_link" in names


asyncio.run(main())
