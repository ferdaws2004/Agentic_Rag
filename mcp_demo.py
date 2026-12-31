"""Demonstration of the MCP server: python mcp_demo.py

This client does not import our tools. It starts the server, asks which tools exist, then calls them.
"""
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

FOLDER = Path(__file__).resolve().parent
SERVER = StdioServerParameters(command=sys.executable, args=[str(FOLDER / "mcp_server.py")], cwd=FOLDER)

CALLS = [
    ("search_guides", {"query": "history of the Great Mosque of Kairouan"}),
    ("query_database", {"sql": "SELECT r.name, COUNT(*) AS n FROM regions r JOIN destinations d ON d.region_id = r.region_id "
                               "JOIN activities a ON a.destination_id = d.destination_id GROUP BY r.name ORDER BY n DESC"}),
    ("query_database", {"sql": "DELETE FROM activities"}),
    ("search_tourism_web", {"query": "tourism news Tunisia"}),
]


async def main() -> None:
    async with Client(SERVER) as client:
        print("TOOLS PUBLISHED BY THE SERVER")
        for tool in (await client.list_tools()).tools:
            print(f"- {tool.name}: {tool.description.splitlines()[0]}")
        for name, arguments in CALLS:
            print(f"\n{name}({json.dumps(arguments)})")
            result = await client.call_tool(name, arguments)
            print("  ", result.content[0].text.replace("\n", " ")[:400])


if __name__ == "__main__":
    asyncio.run(main())
