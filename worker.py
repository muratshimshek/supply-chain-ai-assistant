import asyncio
import os
from concurrent.futures import ThreadPoolExecutor

from temporalio.client import Client
from temporalio.worker import Worker

from workflows import StockAnalysisWorkflow, StockReportWorkflow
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

import logging

from logging_config import configure_logging
configure_logging()
logger = logging.getLogger(__name__)



async def main():
    client = await Client.connect(os.getenv("TEMPORAL_ADDRESS", "localhost:7233"))

    with ThreadPoolExecutor(max_workers=4) as executor:
        worker = Worker(
            client,
            task_queue=os.getenv("TEMPORAL_TASK_QUEUE", "supply-chain-queue"),
            workflows=[
                StockAnalysisWorkflow,
                StockReportWorkflow,
            ],
            activities=[
                fetch_inventory,
                fetch_sales,
                fetch_product_policies,
                calculate_stock_analysis,
                generate_stock_report,
                validate_report_approver,
                finalize_stock_report,
                send_report_email,
            ],
            activity_executor=executor,
        )

        print("Supply Chain Worker started.")

        await worker.run()


if __name__ == "__main__":
    asyncio.run(main())