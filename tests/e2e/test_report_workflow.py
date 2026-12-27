import os
import asyncio
from uuid import uuid4
from pathlib import Path

from temporalio.client import Client
from workflow_models import StockAnalysisRequest


async def main():
    client = await Client.connect(os.getenv("TEMPORAL_ADDRESS", "localhost:7233"))

    request = StockAnalysisRequest(
        user_id=1,
        warehouse_code="TR-IST-001",
        sales_days=30,
    )

    handle = await client.start_workflow(
        "StockReportWorkflow",
        request,
        id=f"stock-report-{uuid4()}",
        task_queue=os.getenv("TEMPORAL_TASK_QUEUE", "supply-chain-queue"),
        result_type=dict,
    )

    async with asyncio.timeout(90):
        while await handle.query("get_status") != "PENDING_APPROVAL":
            await asyncio.sleep(1)
        await handle.signal("submit_approval", args=[3, False])
        result = await handle.result()
    assert Path(result["report_path"]).is_file()
    assert result["approval_status"] == "REJECTED"
    assert "email_delivery" not in result


if __name__ == "__main__":
    asyncio.run(main())
