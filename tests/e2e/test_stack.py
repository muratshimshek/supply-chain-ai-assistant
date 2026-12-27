"""Run only inside a disposable, seeded Compose deployment.

Issue short-lived test tokens in-process for the local seeded identities.
No network login is simulated as part of the login tests in tests.run.
"""
import asyncio
import os
from unittest.mock import patch
from tests.e2e import test_report_api
from tests.integration import test_api_client
from security import create_access_token
from repositories import get_user_by_username, get_inventory
from agent_service import run_agent


def token(name):
    return create_access_token(get_user_by_username(name).id)


async def headers(client, username):
    return {"Authorization": "Bearer " + token(username)}


async def main():
    if os.getenv("DISPOSABLE_STACK") != "yes" or os.getenv("API_BASE_URL") != "http://api:8000":
        raise SystemExit("Use an isolated test stack only.")
    with patch.object(test_api_client, "getpass", return_value=token("murat")):
        await test_api_client.main()
    with patch.object(test_report_api, "login", headers):
        await test_report_api.main()

    # Only inference is mocked. Tool discovery, stdio, FastAPI and SQL are real.
    def converse(messages, tools, system_prompt):
        assert "approve_report" not in {item["toolSpec"]["name"] for item in tools}
        if len(messages) == 1:
            return {"stopReason": "tool_use", "output": {"message": {"role": "assistant",
                    "content": [{"toolUse": {"name": "get_inventory", "toolUseId": "read",
                                            "input": {"warehouse_code": "TR-IST-001"}}}]}}}
        result = messages[-1]["content"][0]["toolResult"]
        assert result["status"] == "success"
        assert result["content"][0]["json"]["data"] == get_inventory("TR-IST-001")
        return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": "verified"}]}}}

    with patch("agent_service.BedrockClient") as model:
        model.return_value.converse.side_effect = converse
        assert await run_agent(token("murat"), "Check inventory") == "verified"
    print("PASS real MCP inventory with simulated Bedrock")


if __name__ == "__main__":
    asyncio.run(main())
