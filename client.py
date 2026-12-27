import asyncio
import sys
from pathlib import Path
from getpass import getpass

from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError


async def main():
    token = getpass("Access token: ")

    transport = StdioTransport(
        command=sys.executable,
        args=[str(Path(__file__).resolve().parent / "server.py")],
        env={"ACCESS_TOKEN": token},
    )

    async with Client(transport) as client:
        tools = await client.list_tools()

        for tool in tools:
            print(f"Name: {tool.name}")
            print(f"Description: {tool.description}")
            print(f"Schema: {tool.input_schema}")
            print("-" * 40)

        inventory = await client.call_tool(
            "get_inventory",
            {"warehouse_code": "TR-IST-001"},
        )

        print("Inventory:", inventory.data)

        sales = await client.call_tool(
            "get_sales",
            {
                "warehouse_code": "TR-IST-001",
                "days": 30,
            },
        )

        print("Sales:", sales.data)

        unauthorized = await client.call_tool(
            "get_inventory",
            {"warehouse_code": "TR-ANK-001"},
        )

        print("Unauthorized response:", unauthorized.data)

        assert unauthorized.data["success"] is False
        assert unauthorized.data["error"]["status_code"] == 403
        assert "data" not in unauthorized.data

        print("PASSED: Unauthorized access blocked")


if __name__ == "__main__":
    asyncio.run(main())