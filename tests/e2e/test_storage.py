"""Check persistence and workflow linkage after tests.e2e.test_stack."""
import asyncio
from pathlib import Path
from sqlalchemy import select
from database import SessionLocal
from models import Report
from temporal_client import SupplyChainTemporalClient
from policy_retriever import PolicyRetriever


async def main():
    with SessionLocal() as db:
        ids = list(db.scalars(select(Report.id)))
    assert ids
    client = SupplyChainTemporalClient()
    for report_id in ids:
        assert await client.get_report_status(report_id) == "APPROVED"
        assert Path("reports", report_id + ".pdf").read_bytes().startswith(b"%PDF")
        assert Path("outbox", report_id + ".eml").is_file()
    assert PolicyRetriever().get_product_policy("PRD-002")["target_days"] == 45
    print("PASS stored reports, workflows, attachments and policies:", len(ids))


if __name__ == "__main__":
    asyncio.run(main())
