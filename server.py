import os
import httpx

from fastmcp import FastMCP
from api_client import SupplyChainAPIClient
from temporal_client import SupplyChainTemporalClient
from workflow_models import StockAnalysisRequest
from temporalio.client import WorkflowFailureError
from temporalio.exceptions import ActivityError, ApplicationError
import asyncio

from policy_retriever import PolicyRetriever

mcp = FastMCP("Stock Analysis Server")

api_client = SupplyChainAPIClient(
    base_url=os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
    access_token=os.environ["ACCESS_TOKEN"],
)

temporal_client = SupplyChainTemporalClient()

def format_http_error(error: httpx.HTTPStatusError) -> dict:
    status_code = error.response.status_code

    messages = {
        401: "Authentication required. Please log in again.",
        403: "Access denied. You do not have permission.",
        404: "Requested resource not found.",
        429: "Request limit exceeded.",
        500: "Internal service error.",
        503: "Service temporarily unavailable.",
    }

    return {
        "success": False,
        "error": {
            "status_code": status_code,
            "message": messages.get(
                status_code,
                "Request failed.",
            ),
        },
    }

@mcp.tool()
async def get_inventory(warehouse_code: str) -> dict:
    """Return current inventory quantities for a warehouse."""
    try:
        data = await api_client.get_inventory(warehouse_code)

        return {
            "success": True,
            "data": data,
        }

    except httpx.HTTPStatusError as error:
        return format_http_error(error)


@mcp.tool()
async def get_sales(
    warehouse_code: str,
    days: int = 30,
) -> dict:
    """Return total product sales for a warehouse over the specified period."""
    try:
        data = await api_client.get_sales(warehouse_code, days)

        return {
            "success": True,
            "data": data,
        }

    except httpx.HTTPStatusError as error:
        return format_http_error(error)

@mcp.tool()
async def analyze_stock(
    warehouse_code: str,
    days: int = 30,
) -> dict:
    """
    Analyze warehouse stock coverage and replenishment needs.

    Retrieves current inventory, historical sales and
    validated product-specific inventory policies.

    Calculates replenishment quantities according to
    company inventory policies.

    Returns inventory, sales, daily demand, stock coverage,
    target stock, additional quantity and policy references.

    Use this tool for stock analysis, replenishment recommendations,
    and stock analysis reports. Separate inventory, sales and
    policy search calls are not required for these requests.
    """
    try:
        profile = await api_client.get_my_profile()

        request = StockAnalysisRequest(
            user_id=profile["id"],
            warehouse_code=warehouse_code,
            sales_days=days,

        )

        results = await temporal_client.analyze_stock(request)

        return {
            "success": True,
            "data": results,
        }

    except httpx.HTTPStatusError as error:
        return format_http_error(error)

    except WorkflowFailureError as error:
        cause = error.cause

        if isinstance(cause, ActivityError):
            cause = cause.cause

        if isinstance(cause, ApplicationError):
            if cause.message == "Access denied.":
                return {
                    "success": False,
                    "error": {
                        "status_code": 403,
                        "message": "Access denied.",
                    },
                }

        return {
            "success": False,
            "error": {
                "message": "Stock analysis workflow failed.",
            },
        }

@mcp.tool()
async def search_inventory_policy(query: str) -> dict:
    """
    Search inventory management policies.

    Use this tool to answer questions about stock coverage,
    replenishment rules and approval requirements.

    Returns relevant policy sections and source references.
    """
    retriever = PolicyRetriever()

    results = await asyncio.to_thread(
        retriever.search,
        query,
        3,
    )

    return {
        "success": True,
        "data": results,
    }

@mcp.tool
async def create_stock_report(
    warehouse_code: str,
    sales_days: int = 30,
) -> dict:
    """Create a PDF stock replenishment report and initiate
    the human approval workflow for the specified warehouse."""

    try:
        data = await api_client.create_report(
            warehouse_code,
            sales_days,
        )

        return {"success": True, "data": data}

    except httpx.HTTPStatusError as error:
        return format_http_error(error)


@mcp.tool
async def get_stock_report_status(
    report_id: str,
) -> dict:
    """Retrieve the current approval status of an existing
    stock report using its report ID."""

    try:
        data = await api_client.get_report_status(report_id)

        return {"success": True, "data": data}

    except httpx.HTTPStatusError as error:
        return format_http_error(error)

if __name__ == "__main__":
    mcp.run()