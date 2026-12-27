import os
import asyncio
from uuid import uuid4

from temporalio.client import Client, WorkflowFailureError
from temporalio.exceptions import ActivityError, ApplicationError

from workflow_models import StockAnalysisRequest
from workflows import StockAnalysisWorkflow


async def main():
    client = await Client.connect(os.getenv("TEMPORAL_ADDRESS", "localhost:7233"))

    request = StockAnalysisRequest(
        user_id=2,
        warehouse_code="TR-IST-001",
    )

    try:
        await client.execute_workflow(
            StockAnalysisWorkflow.run,
            request,
            id=f"unauthorized-test-{uuid4()}",
            task_queue=os.getenv("TEMPORAL_TASK_QUEUE", "supply-chain-queue"),
        )

    except WorkflowFailureError as error:
        assert isinstance(error.cause, ActivityError)

        cause = error.cause.cause

        assert isinstance(cause, ApplicationError)
        assert cause.message == "Access denied."
        assert cause.non_retryable is True

        print("PASSED: Unauthorized workflow blocked")

    else:
        raise AssertionError("Unauthorized access was allowed.")


if __name__ == "__main__":
    asyncio.run(main())