"""Real Temporal test server, controlled activity implementations, no AWS."""
import asyncio
from datetime import timedelta
from temporalio import activity
from temporalio.client import WorkflowFailureError
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment, FastForwardInterruptedError
from temporalio.worker import Worker, Replayer

from workflow_models import StockAnalysisRequest
from workflows import StockAnalysisWorkflow, StockReportWorkflow


async def main():
    sales_started = asyncio.Event()
    inventory_started = asyncio.Event()
    attempts = []
    deliveries = []

    @activity.defn(name="fetch_inventory")
    async def inventory(request):
        inventory_started.set()
        await asyncio.wait_for(sales_started.wait(), 5)
        attempts.append(activity.info().attempt)
        if len(attempts) == 1:
            raise ApplicationError("Test transient failure")
        return []

    @activity.defn(name="fetch_sales")
    async def sales(request):
        sales_started.set()
        await asyncio.wait_for(inventory_started.wait(), 5)
        return []

    @activity.defn(name="fetch_product_policies")
    async def policies(request, items):
        return {}

    @activity.defn(name="calculate_stock_analysis")
    async def calculate(request, items, totals, rules):
        return []

    @activity.defn(name="generate_stock_report")
    async def generate(request, results):
        return {"report_data": {}}

    @activity.defn(name="validate_report_approver")
    async def validate(user, warehouse):
        return user == 3

    @activity.defn(name="finalize_stock_report")
    async def finalize(request, report, status, user, timestamp):
        if activity.info().workflow_id == "failure":
            raise ApplicationError("Test PDF failure", non_retryable=True)
        return {"approval_status": status}

    @activity.defn(name="send_report_email")
    async def deliver(request, report, user):
        deliveries.append(report["approval_status"])
        return {}

    async with await WorkflowEnvironment.start_time_skipping_v2(
        dev_server_extra_args=["--dynamic-config-value", "system.workflowTimeSkippingEnabled=true"]
    ) as env:
        async with Worker(env.client, task_queue="clock-test",
                          workflows=[StockAnalysisWorkflow, StockReportWorkflow],
                          activities=[inventory, sales, policies, calculate, generate,
                                      validate, finalize, deliver]):
            for name in ["expired", "failure", "approved"]:
                async with asyncio.timeout(45):
                    handle = await env.client.start_workflow(
                        StockReportWorkflow.run, StockAnalysisRequest(1, "TR-IST-001"),
                        id=name, task_queue="clock-test")
                    while await handle.query("get_status") != "PENDING_APPROVAL":
                        await asyncio.sleep(0.1)
                    if name == "expired":
                        try:
                            await env.fast_forward(handle, timedelta(hours=25))
                        except FastForwardInterruptedError:
                            # Expiration may close the workflow before the target time.
                            assert await handle.query("get_status") == "EXPIRED"
                    else:
                        await handle.signal("submit_approval", args=[3, True])
                    try:
                        result = await handle.result()
                        assert result["approval_status"] == name.upper()
                    except WorkflowFailureError:
                        assert name == "failure"
                        assert await handle.query("get_status") == "FINALIZATION_FAILED"
                    history = await handle.fetch_history()
                    assert any(e.marker_recorded_event_attributes.marker_name == "core_patch"
                               for e in history.events)
                    await Replayer(workflows=[StockReportWorkflow]).replay_workflow(history)
                    print("Replayed", name)
    assert attempts == [1, 2, 1, 1]
    assert deliveries == ["APPROVED"]


if __name__ == "__main__":
    asyncio.run(main())
