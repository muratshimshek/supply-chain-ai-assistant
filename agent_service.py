import asyncio
import sys
from pathlib import Path
from bedrock_client import BedrockClient
import re
import os
from api_client import SupplyChainAPIClient

from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError
import logging
from time import perf_counter
from agent_registry import AgentRegistry

from logging_config import configure_logging
configure_logging()
logger = logging.getLogger(__name__)


def clean_response(text: str) -> str:
    text = re.sub(
        r"<thinking>.*?</thinking>",
        "",
        text,
        flags=re.DOTALL,
    )

    text = text.replace("<response>", "")
    text = text.replace("</response>", "")

    return text.strip()


def convert_mcp_tools(mcp_tools: list) -> list[dict]:
    return [
        {
            "toolSpec": {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": {
                    "json": tool.input_schema
                },
            }
        }
        for tool in mcp_tools
    ]


async def run_agent(token: str, user_request: str) -> str:
    registry = AgentRegistry()

    agent_config = registry.resolve_agent(
        agent_id="supply-chain-assistant",
        version=os.getenv("AGENT_VERSION"),
    )

    logger.info(
        "Agent resolved | agent_id=%s | version=%s | model=%s",
        agent_config["agent_id"],
        agent_config["version"],
        agent_config["model_id"],
    )


    api_client = SupplyChainAPIClient(
        base_url=os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
        access_token=token,
    )

    profile = await api_client.get_my_profile()

    system_prompt = (
        "You are a supply chain AI assistant.\n"
        "Respond in the same language as the user.\n\n"

        "Data and security rules:\n"
        "Use tools to retrieve actual business data.\n"
        "Never invent inventory or sales quantities.\n"
        "Use the verified warehouse code when the user "
        "refers to their own warehouse.\n"
        "If no warehouse is assigned, ask for a warehouse code.\n"
        "Never assume access permissions.\n\n"

        "Tool selection rules:\n"
        "Use analyze_stock for stock analysis and replenishment "
        "calculations when no formal report is requested.\n"
        "Use create_stock_report for formal reports, PDF reports, "
        "or reports requiring human approval.\n"
        "If a request includes both stock analysis and formal "
        "report creation, call only create_stock_report.\n"
        "Do not call analyze_stock together with create_stock_report "
        "because the report workflow performs its own analysis.\n"
        "Do not call get_inventory or get_sales separately "
        "when the selected tool already retrieves those values.\n"
        "Use get_stock_report_status to retrieve the status "
        "of an existing report.\n\n"

        "Analysis rules:\n"
        "Never calculate replenishment quantities yourself.\n"
        "Use only validated stock analysis results.\n"
        "Include the total additional quantity from validated "
        "analysis results when available.\n"
        "Include policy references for each product when "
        "presenting detailed analysis results.\n\n"

        "Report and approval rules:\n"
        "Never approve or reject reports on behalf of a human.\n"
        "After creating a report, provide its report ID "
        "and current status.\n"
        "Do not invent report contents that have not been retrieved.\n"
        "Never claim that a report is ready or approved "
        "unless its status has been verified.\n"
        "Never promise future notifications or background monitoring "
        "unless a notification mechanism is available.\n\n"

        "Verified user context:\n"
        f"Role: {profile['role']}\n"
        f"Country code: {profile['country_code']}\n"
        f"Warehouse code: {profile['warehouse_code']}\n"
    )

    transport = StdioTransport(
        command=sys.executable,
        args=[
            str(Path(__file__).resolve().parent / "server.py")
        ],
        env={
            "ACCESS_TOKEN": token,
            **{key: os.environ[key] for key in (
                "API_BASE_URL", "TEMPORAL_ADDRESS", "TEMPORAL_TASK_QUEUE",
                "OPENSEARCH_HOST", "OPENSEARCH_PORT", "AWS_BEARER_TOKEN_BEDROCK",
                "AWS_EC2_METADATA_DISABLED", "AWS_DEFAULT_REGION",
            ) if os.getenv(key)},
        },
    )

    async with Client(transport) as client:
        mcp_tools = await client.list_tools()
        allowed_tools = set(agent_config["allowed_tools"])

        mcp_tools = [
            tool
            for tool in mcp_tools
            if tool.name in allowed_tools
        ]

        bedrock_tools = convert_mcp_tools(mcp_tools)

        llm = BedrockClient(
            model_id=agent_config["model_id"],
        )

        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "text": user_request
                    }
                ],
            }
        ]

        available_tools = {tool.name for tool in mcp_tools}
        max_iterations = 5

        for iteration in range(max_iterations):
            llm_start_time = perf_counter()

            response = await asyncio.to_thread(
                llm.converse,
                messages,
                bedrock_tools,
                system_prompt=system_prompt,
            )

            usage = response.get("usage", {})

            logger.info(
                "LLM invocation | iteration=%s | "
                "input_tokens=%s | output_tokens=%s | "
                "total_tokens=%s | duration_ms=%.2f | "
                "stop_reason=%s",
                iteration + 1,
                usage.get("inputTokens", 0),
                usage.get("outputTokens", 0),
                usage.get("totalTokens", 0),
                (perf_counter() - llm_start_time) * 1000,
                response.get("stopReason", "unknown"),
            )

            assistant_message = response["output"]["message"]
            messages.append(assistant_message)

            if response["stopReason"] == "end_turn":
                response_parts = [
                    clean_response(block["text"])
                    for block in assistant_message["content"]
                    if "text" in block
                ]

                return "\n".join(response_parts)

            if response["stopReason"] != "tool_use":
                logger.warning(
                    "Unexpected stop reason: %s",
                    response["stopReason"],
                )
                return "The agent could not complete the request."

            tool_results = []

            for block in assistant_message["content"]:
                if "toolUse" not in block:
                    continue

                tool_use = block["toolUse"]
                tool_name = tool_use["name"]
                tool_input = tool_use["input"]

                if tool_name not in available_tools:
                    raise ValueError("Unknown tool requested.")

                logger.info(
                    "MCP tool selected | tool=%s",
                    tool_name,
                )

                tool_start_time = perf_counter()

                try:
                    result = await client.call_tool(tool_name, tool_input)

                    logger.info(
                        "MCP tool completed | tool=%s | duration_ms=%.2f",
                        tool_name,
                        (perf_counter() - tool_start_time) * 1000,
                    )

                    payload = result.data

                    if payload["success"]:
                        content = [
                            {"json": {"data": payload["data"]}}
                        ]
                        status = "success"

                    else:
                        if tool_name == "analyze_stock":
                            return "Stock analysis failed. No verified result is available."

                        content = [
                            {"json": {"error": payload["error"]}}
                        ]
                        status = "error"



                except ToolError:
                    logger.warning(
                        "MCP tool failed | tool=%s | duration_ms=%.2f",
                        tool_name,
                        (perf_counter() - tool_start_time) * 1000,
                    )

                    if tool_name == "analyze_stock":
                        return "Stock analysis failed. No verified result is available."


                    content = [
                        {"text": "Tool execution failed. Data unavailable."}
                    ]
                    status = "error"

                tool_results.append({
                    "toolResult": {
                        "toolUseId": tool_use["toolUseId"],
                        "content": content,
                        "status": status,
                    }
                })

            messages.append({
                "role": "user",
                "content": tool_results,
            })

        return("Maximum agent iterations reached.")
