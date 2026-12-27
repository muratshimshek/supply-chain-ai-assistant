"""Read completed histories without signalling or changing running workflows."""
import asyncio
import os
from dotenv import load_dotenv
from collections import Counter

from temporalio.client import Client
from temporalio.worker import Replayer
from workflows import StockReportWorkflow


async def main():
    load_dotenv()
    client = await Client.connect(os.getenv("TEMPORAL_ADDRESS", "localhost:7233"))
    replayer = Replayer(workflows=[StockReportWorkflow])
    kinds = Counter()
    query = "WorkflowType='StockReportWorkflow' AND ExecutionStatus='Completed'"
    async for execution in client.list_workflows(query):
        history = await client.get_workflow_handle(execution.id, run_id=execution.run_id).fetch_history()
        kind = "legacy"
        for event in history.events:
            if event.HasField("activity_task_completed_event_attributes"):
                for payload in event.activity_task_completed_event_attributes.result.payloads:
                    if b'"report_data"' in payload.data and kind == "legacy":
                        kind = "unmarked"
            if event.marker_recorded_event_attributes.marker_name == "core_patch":
                kind = "patched"
        await replayer.replay_workflow(history)
        kinds[kind] += 1
    print("Replayed histories:", dict(kinds))
    assert kinds, "No completed report histories were available"


if __name__ == "__main__":
    asyncio.run(main())
