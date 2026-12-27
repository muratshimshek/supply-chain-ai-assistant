from pathlib import Path
from uuid import UUID
from tempfile import NamedTemporaryFile
import os
import logging

from temporalio import activity
from temporalio.exceptions import ApplicationError
from sqlalchemy import select

from database import SessionLocal
from models import User, Warehouse
from authorization import can_access_warehouse
from repositories import get_inventory, get_sales
from workflow_models import StockAnalysisRequest
from stock_analysis import analyze_warehouse
from policy_retriever import PolicyRetriever
from report_service import build_stock_report
from report_generator import generate_stock_report_pdf
from email_service import LocalEmailService

logger = logging.getLogger(__name__)


def authorize_request(request: StockAnalysisRequest) -> None:
    with SessionLocal() as session:
        user = session.get(User, request.user_id)

        warehouse = session.scalar(
            select(Warehouse).where(
                Warehouse.code == request.warehouse_code
            )
        )

        if user is None or warehouse is None:
            raise ApplicationError(
                "User or warehouse not found.",
                non_retryable=True,
            )

        if not can_access_warehouse(user, warehouse):
            logger.warning(
                "Warehouse access denied | user_id=%s | warehouse=%s",
                request.user_id,
                request.warehouse_code,
            )

            raise ApplicationError(
                "Access denied.",
                non_retryable=True,
            )


@activity.defn
def fetch_inventory(request: StockAnalysisRequest) -> list[dict]:
    authorize_request(request)

    return get_inventory(request.warehouse_code)


@activity.defn
def fetch_sales(request: StockAnalysisRequest) -> list[dict]:
    authorize_request(request)

    return get_sales(
        request.warehouse_code,
        request.sales_days,
    )


@activity.defn
def calculate_stock_analysis(
    request: StockAnalysisRequest,
    inventory: list[dict],
    sales: list[dict],
    policies: dict,
) -> list[dict]:

    authorize_request(request)

    try:
        return analyze_warehouse(
            inventory=inventory,
            sales=sales,
            sales_days=request.sales_days,
            policies=policies,
        )

    except ValueError as error:
        raise ApplicationError(
            str(error),
            non_retryable=True,
        ) from error


@activity.defn
def fetch_product_policies(
    request: StockAnalysisRequest,
    inventory: list[dict],
) -> dict:

    authorize_request(request)

    retriever = PolicyRetriever()

    policies = {}

    try:
        for item in inventory:
            sku = item["sku"]

            policies[sku] = retriever.get_product_policy(sku)

    except ValueError as error:
        raise ApplicationError(
            str(error),
            non_retryable=True,
        ) from error

    return policies


def report_file(workflow_id: str) -> Path:
    prefix = "stock-report-"
    try:
        if not workflow_id.startswith(prefix) or str(UUID(workflow_id[len(prefix):])) != workflow_id[len(prefix):]:
            raise ValueError
    except ValueError as exc:
        raise ApplicationError("Invalid report identifier.", non_retryable=True) from exc
    path = Path("reports") / f"{workflow_id}.pdf"
    if path.is_symlink():
        raise ApplicationError("Invalid report path.", non_retryable=True)
    return path


@activity.defn
def generate_stock_report(
    request: StockAnalysisRequest,
    results: list[dict],
) -> dict:

    authorize_request(request)

    report = build_stock_report(
        warehouse_code=request.warehouse_code,
        sales_days=request.sales_days,
        results=results,
    )

    report["approval_status"] = "PENDING_APPROVAL"

    workflow_id = activity.info().workflow_id

    output_path = generate_stock_report_pdf(
        report=report,
        output_path=str(report_file(workflow_id)),
    )

    logger.info(
        "Report generated | workflow_id=%s | warehouse=%s",
        workflow_id,
        request.warehouse_code,
    )

    return {
        "report_id": workflow_id,
        "report_path": output_path,
        "warehouse_code": request.warehouse_code,
        "total_additional_quantity": report["total_additional_quantity"],
        "approval_status": "PENDING_APPROVAL",
        "report_data": report,
    }


@activity.defn
def validate_report_approver(
    approver_id: int,
    warehouse_code: str,
) -> bool:

    with SessionLocal() as session:
        user = session.get(User, approver_id)

        warehouse = session.scalar(
            select(Warehouse).where(
                Warehouse.code == warehouse_code
            )
        )

        if user is None or warehouse is None:
            return False

        if user.role not in (
            "country_manager",
            "global_manager",
        ):
            return False

        return can_access_warehouse(user, warehouse)


@activity.defn
def finalize_stock_report(
    request: StockAnalysisRequest,
    report: dict,
    approval_status: str,
    approver_id: int | None,
    decision_at: str,
) -> dict:

    authorize_request(request)

    if approval_status not in (
        "APPROVED",
        "REJECTED",
        "EXPIRED",
    ):
        raise ApplicationError(
            "Invalid final approval status.",
            non_retryable=True,
        )

    report_data = dict(report["report_data"])

    report_data["approval_status"] = approval_status
    report_data["decision_at"] = decision_at

    if approval_status in ("APPROVED", "REJECTED"):
        if approver_id is None:
            raise ApplicationError(
                "Approver is required.",
                non_retryable=True,
            )

        if not validate_report_approver(
            approver_id,
            request.warehouse_code,
        ):
            raise ApplicationError(
                "Approver authorization denied.",
                non_retryable=True,
            )

        with SessionLocal() as session:
            approver = session.get(User, approver_id)

            if approver is None:
                raise ApplicationError(
                    "Approver not found.",
                    non_retryable=True,
                )

            report_data["approver_username"] = approver.username

    elif approver_id is not None:
        raise ApplicationError(
            "Expired report cannot have an approver.",
            non_retryable=True,
        )

    report_path = report_file(activity.info().workflow_id)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with NamedTemporaryFile(
        dir=report_path.parent,
        suffix=".pdf",
        delete=False,
    ) as temporary_file:
        temporary_path = Path(temporary_file.name)

    try:
        generate_stock_report_pdf(
            report=report_data,
            output_path=str(temporary_path),
        )

        os.replace(temporary_path, report_path)

    finally:
        temporary_path.unlink(missing_ok=True)

    logger.info(
        "Report finalized | report_id=%s | status=%s | approver_id=%s",
        report["report_id"],
        approval_status,
        approver_id,
    )

    return {
        **report,
        "approval_status": approval_status,
        "approver_id": approver_id,
        "decision_at": decision_at,
        "report_data": report_data,
    }


@activity.defn
def send_report_email(
    request: StockAnalysisRequest,
    report: dict,
    approver_id: int,
) -> dict:

    authorize_request(request)

    if not validate_report_approver(
        approver_id,
        request.warehouse_code,
    ):
        raise ApplicationError(
            "Approver authorization denied.",
            non_retryable=True,
        )

    if report["approval_status"] != "APPROVED":
        raise ApplicationError(
            "Report is not approved.",
            non_retryable=True,
        )

    logger.info(
        "Email processing started | report_id=%s | attempt=%s",
        report["report_id"],
        activity.info().attempt,
    )

    service = LocalEmailService()

    email_path = service.send_report(
        report_id=report["report_id"],
        report_path=str(report_file(activity.info().workflow_id)),
        recipient="manager@example.com",
    )

    logger.info(
        "Email queued locally | report_id=%s | workflow_id=%s",
        report["report_id"],
        activity.info().workflow_id,
    )

    return {
        "status": "QUEUED_LOCALLY",
        "email_path": email_path,
        "idempotency_key": report["report_id"],
    }