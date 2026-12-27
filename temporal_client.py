import os
from uuid import uuid4

from dotenv import load_dotenv
from temporalio.client import Client

from workflow_models import StockAnalysisRequest

load_dotenv()


class SupplyChainTemporalClient:

    def __init__(self):
        self.address = os.getenv(
            "TEMPORAL_ADDRESS", "localhost:7233"
        )

        self.task_queue = os.getenv(
            "TEMPORAL_TASK_QUEUE", "supply-chain-queue"
        )

        self.client: Client | None = None
    async def get_client(self) -> Client:
        if self.client is None:
            self.client = await Client.connect(self.address)

        return self.client
    async def analyze_stock(
        self,
        request: StockAnalysisRequest,
    ) -> list[dict]:

        if self.client is None:
            self.client = await Client.connect(self.address)

        return await self.client.execute_workflow(
            "StockAnalysisWorkflow",
            request,
            id=f"stock-analysis-{uuid4()}",
            task_queue=self.task_queue,
            result_type=list[dict],
        )

    async def start_stock_report(
        self,
        request: StockAnalysisRequest,
    ) -> str:

        client = await self.get_client()

        handle = await client.start_workflow(
            "StockReportWorkflow",
            request,
            id=f"stock-report-{uuid4()}",
            task_queue=self.task_queue,
            result_type=dict,
        )

        return handle.id

    async def get_report_status(
        self,
        report_id: str,
    ) -> str:

        client = await self.get_client()
        handle = client.get_workflow_handle(report_id)

        return await handle.query("get_status")

    async def submit_report_approval(
        self,
        report_id: str,
        approver_id: int,
        approved: bool,
    ) -> None:

        client = await self.get_client()
        handle = client.get_workflow_handle(report_id)

        await handle.signal(
            "submit_approval",
            args=[approver_id, approved],
        )

    async def get_report_context(
        self,
        report_id: str,
    ) -> dict:

        client = await self.get_client()
        handle = client.get_workflow_handle(report_id)

        return await handle.query("get_report_context")