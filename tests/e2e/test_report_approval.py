import os
import asyncio
from uuid import uuid4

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

    print(f"Workflow started: {handle.id}")

    for _ in range(60):
        status = await handle.query("get_status")

        if status == "PENDING_APPROVAL":
            break

        await asyncio.sleep(1)
    else:
        raise TimeoutError("Report is not ready for approval.")

    print("Status: PENDING_APPROVAL")

    # Unauthorized approval: Murat
    await handle.signal(
        "submit_approval",
        args=[1, True],
    )

    await asyncio.sleep(3)

    status = await handle.query("get_status")

    assert status == "PENDING_APPROVAL"

    print("Unauthorized approval rejected.")

    # Authorized approval: Mehmet
    await handle.signal(
        "submit_approval",
        args=[3, True],
    )

    result = await asyncio.wait_for(
        handle.result(),
        timeout=60,
    )

    assert result["approval_status"] == "APPROVED"
    assert result["approver_id"] == 3

    print("Authorized approval accepted.")
    print("Workflow result:", result)
    print("HITL test passed.")


if __name__ == "__main__":
    asyncio.run(main())