import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

with workflow.unsafe.imports_passed_through():
    from workflow_models import StockAnalysisRequest
    from activities import (
        fetch_inventory,
        fetch_sales,
        fetch_product_policies,
        calculate_stock_analysis,
        generate_stock_report,
        validate_report_approver,
        finalize_stock_report,
        send_report_email,
    )


@workflow.defn
class StockAnalysisWorkflow:

    @workflow.run
    async def run(
        self,
        request: StockAnalysisRequest,
    ) -> list[dict]:

        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=10),
            maximum_attempts=5,
        )

        inventory, sales = await asyncio.gather(
            workflow.execute_activity(
                fetch_inventory,
                request,
                start_to_close_timeout=timedelta(seconds=15),
                retry_policy=retry_policy,
            ),
            workflow.execute_activity(
                fetch_sales,
                request,
                start_to_close_timeout=timedelta(seconds=15),
                retry_policy=retry_policy,
            ),
        )

        policies = await workflow.execute_activity(
            fetch_product_policies,
            args=[request, inventory],
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=retry_policy,
        )

        return await workflow.execute_activity(
            calculate_stock_analysis,
            args=[request, inventory, sales, policies],
            start_to_close_timeout=timedelta(seconds=15),
            retry_policy=retry_policy,
        )


@workflow.defn
class StockReportWorkflow:

    def __init__(self):
        self.approval_decision: bool | None = None
        self.status = "PROCESSING"
        self.warehouse_code: str | None = None
        self.approver_id: int | None = None
        self.decision_at: str | None = None
        self.supports_finalization = False

    @workflow.signal
    async def submit_approval(
        self,
        approver_id: int,
        approved: bool,
    ):
        if (
            self.status != "PENDING_APPROVAL"
            or self.approval_decision is not None
        ):
            return

        try:
            authorized = await workflow.execute_activity(
                validate_report_approver,
                args=[approver_id, self.warehouse_code],
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=RetryPolicy(
                    maximum_attempts=3,
                ),
            )

        except ActivityError:
            return

        if (
            authorized
            and self.status == "PENDING_APPROVAL"
            and self.approval_decision is None
        ):
            self.approval_decision = approved
            self.approver_id = approver_id
            self.decision_at = workflow.now().isoformat()

            if self.supports_finalization:
                self.status = "FINALIZING"

    @workflow.query
    def get_status(self) -> str:
        return self.status

    @workflow.query
    def get_report_context(self) -> dict:
        return {
            "warehouse_code": self.warehouse_code,
            "status": self.status,
        }

    @workflow.run
    async def run(
        self,
        request: StockAnalysisRequest,
    ) -> dict:

        self.warehouse_code = request.warehouse_code

        results = await workflow.execute_child_workflow(
            StockAnalysisWorkflow.run,
            request,
            id=f"{workflow.info().workflow_id}-analysis",
        )

        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=10),
            maximum_attempts=5,
        )

        report = await workflow.execute_activity(
            generate_stock_report,
            args=[request, results],
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=retry_policy,
        )

        self.supports_finalization = "report_data" in report

        self.status = "PENDING_APPROVAL"

        # Two pre-patch worker builds returned identical generation payloads but
        # scheduled different commands. Temporal records the build per task.
        if not self.supports_finalization and workflow.info().get_current_build_id() == (
            "69e011c3eb463ddbfd0013e7b2a8f041"  # Before the approval timer
        ):
            return report

        try:
            await workflow.wait_condition(
                lambda: self.approval_decision is not None,
                timeout=timedelta(hours=24),
            )

        except asyncio.TimeoutError:
            pass

        if not self.supports_finalization:
            if self.approval_decision is None:
                self.status = "EXPIRED"
                report["approval_status"] = self.status
                return report

            if self.approval_decision:
                self.status = "APPROVED"
            else:
                self.status = "REJECTED"

            report["approval_status"] = self.status
            report["approver_id"] = self.approver_id

            if self.status == "APPROVED" and workflow.info().get_current_build_id() != (
                "89b427fb7e0cbaef3b795d81964a5c22"  # Before email delivery
            ):
                report["email_delivery"] = await workflow.execute_activity(
                    send_report_email,
                    args=[request, report, self.approver_id],
                    start_to_close_timeout=timedelta(seconds=30),
                    retry_policy=retry_policy,
                )

            return report

        workflow.patched("report-finalization-v1")

        if self.approval_decision is None:
            final_status = "EXPIRED"
            self.decision_at = workflow.now().isoformat()

        elif self.approval_decision:
            final_status = "APPROVED"

        else:
            final_status = "REJECTED"

        self.status = "FINALIZING"

        try:
            report = await workflow.execute_activity(
                finalize_stock_report,
                args=[
                    request,
                    report,
                    final_status,
                    self.approver_id,
                    self.decision_at,
                ],
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry_policy,
            )

        except ActivityError:
            self.status = "FINALIZATION_FAILED"
            raise

        self.status = final_status

        if self.status == "APPROVED":
            report["email_delivery"] = await workflow.execute_activity(
                send_report_email,
                args=[request, report, self.approver_id],
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry_policy,
            )

        return report