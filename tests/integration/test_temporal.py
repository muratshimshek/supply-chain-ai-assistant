import os
import asyncio

from temporalio.client import Client


async def main():
    client = await Client.connect(os.getenv("TEMPORAL_ADDRESS", "localhost:7233"))

    healthy = await client.service_client.check_health()

    assert healthy, "Temporal Server is not healthy."

    print("PASSED: Temporal Server connection")


if __name__ == "__main__":
    asyncio.run(main())