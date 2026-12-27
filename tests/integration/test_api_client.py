import os
import asyncio
from getpass import getpass

import httpx

from api_client import SupplyChainAPIClient


async def main():
    token = getpass("Access token: ")

    client = SupplyChainAPIClient(
        base_url=os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
        access_token=token,
    )

    inventory = await client.get_inventory("TR-IST-001")

    print("Inventory:")
    for item in inventory:
        print(item)


    sales = await client.get_sales("TR-IST-001", 30)

    print("\nSales:")
    for item in sales:
        print(item)

    try:
        await client.get_inventory("TR-ANK-001")
    except httpx.HTTPStatusError as error:
        assert error.response.status_code == 403
    else:
        raise AssertionError("Cross-warehouse request succeeded")


if __name__ == "__main__":
    asyncio.run(main())
