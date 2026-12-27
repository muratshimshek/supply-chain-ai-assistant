"""Check for active workflow pollers on this deployment's queue."""
import asyncio
from temporalio.api.taskqueue.v1 import TaskQueue
from temporalio.api.workflowservice.v1 import DescribeTaskQueueRequest
from temporal_client import SupplyChainTemporalClient


async def main():
    connection = SupplyChainTemporalClient()
    client = await connection.get_client()
    state = await client.workflow_service.describe_task_queue(
        DescribeTaskQueueRequest(namespace=client.namespace, task_queue=TaskQueue(name=connection.task_queue))
    )
    if not state.pollers:
        raise SystemExit("No workflow pollers")


if __name__ == "__main__":
    asyncio.run(main())
