import os
import asyncio
import json
import math
from uuid import uuid4

from temporalio.client import Client

from workflow_models import StockAnalysisRequest
from workflows import StockAnalysisWorkflow


async def main():
    client = await Client.connect(os.getenv("TEMPORAL_ADDRESS", "localhost:7233"))

    request = StockAnalysisRequest(
        user_id=2,
        warehouse_code="TR-ANK-001",
        sales_days=30,
    )

    result = await client.execute_workflow(
        StockAnalysisWorkflow.run,
        request,
        id=f"stock-analysis-{uuid4()}",
        task_queue=os.getenv("TEMPORAL_TASK_QUEUE", "supply-chain-queue"),
    )

    print(json.dumps(result, indent=4))

    total = sum(
        item["additional_quantity"]
        for item in result
    )

    assert len(result) == 5
    for row in result:
        target = math.ceil(row["total_sales"] * row["target_days"] / request.sales_days)
        assert row["additional_quantity"] == max(0, target - row["quantity"])
        assert row["policy_id"]

    print(f"Total additional quantity: {total}")
    print("PASSED: Stock Analysis Workflow")


if __name__ == "__main__":
    asyncio.run(main())