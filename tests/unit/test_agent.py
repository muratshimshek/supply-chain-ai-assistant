"""Simulated model, profile and MCP responses. No network access."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from agent_service import run_agent


async def main():
    with patch("agent_service.SupplyChainAPIClient") as api, patch("agent_service.Client") as mcp, \
         patch("agent_service.BedrockClient") as model:
        api.return_value.get_my_profile = AsyncMock(return_value={
            "role": "warehouse_manager", "country_code": "TR", "warehouse_code": "TR-IST-001"})
        client = mcp.return_value.__aenter__.return_value
        client.list_tools.return_value = [
            SimpleNamespace(name=name, description=name, input_schema={})
            for name in ("get_inventory", "get_sales", "approve_report")
        ]
        client.call_tool.return_value = SimpleNamespace(data={"success": False, "error": {"status_code": 403}})
        for name in ("approve_report", "get_inventory", "get_sales"):
            def converse(messages, tools, system_prompt):
                assert {t["toolSpec"]["name"] for t in tools} == {"get_inventory", "get_sales"}
                if len(messages) > 1:
                    result = messages[-1]["content"][0]["toolResult"]
                    assert result["status"] == "error"
                    assert result["content"] == [{"json": {"error": {"status_code": 403}}}]
                    return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": "Unavailable"}]}}}
                block = {"toolUse": {"name": name, "input": {}, "toolUseId": "request"}}
                return {"stopReason": "tool_use", "output": {"message": {"content": [block]}}}

            model.return_value.converse.side_effect = converse
            if name == "approve_report":
                try:
                    await run_agent("", "test")
                except ValueError as exc:
                    assert "Unknown tool" in str(exc)
                else:
                    raise AssertionError("Unlisted tool allowed")
                client.call_tool.assert_not_awaited()
            else:
                assert await run_agent("", "test") == "Unavailable"


if __name__ == "__main__":
    asyncio.run(main())
