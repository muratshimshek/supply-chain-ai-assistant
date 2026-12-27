import asyncio
from getpass import getpass

from agent_service import run_agent


async def main():
    token = getpass("Access token: ")
    user_request = input("Your request: ")

    response = await run_agent(
        token=token,
        user_request=user_request,
    )

    print(f"\n{response}")


if __name__ == "__main__":
    asyncio.run(main())