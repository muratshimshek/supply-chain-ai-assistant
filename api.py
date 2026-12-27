from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field, StrictBool
from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from repositories import create_report_record

from security import decode_access_token
from repositories import get_user_by_id
from models import User
from auth_service import authenticate_user
from repositories import get_warehouse_by_code, get_inventory
from authorization import can_access_warehouse
from fastapi import Query
from repositories import get_sales, get_accessible_reports
from database import SessionLocal
from models import Country, Warehouse
import asyncio

from temporal_client import SupplyChainTemporalClient
from workflow_models import StockAnalysisRequest
from temporalio.service import RPCError, RPCStatusCode
from time import perf_counter
from uuid import uuid4, UUID
from fastapi import Request
import logging
from agent_service import run_agent
import httpx

from logging_config import configure_logging
configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Supply Chain AI Assistant API",
    version="1.0.0",
)

static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse(static_dir / "index.html")


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path in ("/auth/login", "/chat"):
        return JSONResponse(status_code=422, content={"detail": "Invalid request body"})
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = str(uuid4())
    start_time = perf_counter()

    try:
        response = await call_next(request)

    except Exception as error:
        logger.error(
            "Request failed | request_id=%s | method=%s | type=%s",
            request_id,
            request.method,
            type(error).__name__,
        )
        response = JSONResponse(status_code=500, content={"detail": "Internal server error"})

    duration_ms = (perf_counter() - start_time) * 1000

    route = request.scope.get("route")
    route_path = getattr(route, "path", "unknown")

    logger.info(
        "HTTP request | request_id=%s | method=%s | "
        "route=%s | status=%s | duration_ms=%.2f",
        request_id,
        request.method,
        route_path,
        response.status_code,
        duration_ms,
    )

    response.headers["X-Request-ID"] = request_id

    return response

bearer_scheme = HTTPBearer(auto_error=False)

temporal_client = SupplyChainTemporalClient()


class ReportRequest(BaseModel):
    warehouse_code: str
    sales_days: int = Field(default=30, ge=1, le=365)


class ApprovalRequest(BaseModel):
    approved: StrictBool


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    response: str

class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/auth/login", response_model=LoginResponse)
def login(request: LoginRequest):
    token = authenticate_user(
        request.username,
        request.password,
    )

    if token is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    return LoginResponse(access_token=token)

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = decode_access_token(credentials.credentials)

    user = get_user_by_id(user_id) if user_id is not None else None

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


@app.get("/auth/me")
def get_my_profile(
    user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        country = (
            session.get(Country, user.country_id)
            if user.country_id is not None
            else None
        )

        warehouse = (
            session.get(Warehouse, user.warehouse_id)
            if user.warehouse_id is not None
            else None
        )

        return {
            "id": user.id,
            "username": user.username,
            "role": user.role,
            "country_id": user.country_id,
            "warehouse_id": user.warehouse_id,
            "country_code": country.code if country else None,
            "warehouse_code": warehouse.code if warehouse else None,
        }

@app.get("/warehouses/{warehouse_code}/inventory")
def read_inventory(
    warehouse_code: str,
    user: User = Depends(get_current_user),
):
    warehouse = get_warehouse_by_code(warehouse_code)

    if warehouse is None:
        raise HTTPException(
            status_code=404,
            detail="Warehouse not found",
        )

    if not can_access_warehouse(user, warehouse):
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    return get_inventory(warehouse_code)


@app.get("/warehouses/{warehouse_code}/sales")
def read_sales(
    warehouse_code: str,
    days: int = Query(default=30, ge=1, le=365),
    user: User = Depends(get_current_user),
):
    warehouse = get_warehouse_by_code(warehouse_code)

    if warehouse is None:
        raise HTTPException(
            status_code=404,
            detail="Warehouse not found",
        )

    if not can_access_warehouse(user, warehouse):
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    return get_sales(warehouse_code, days)

async def get_authorized_report(
    report_id: str,
    user: User,
) -> dict:

    if not report_id.startswith("stock-report-"):
        raise HTTPException(
            status_code=404,
            detail="Report not found",
        )

    try:
        context = await temporal_client.get_report_context(
            report_id
        )
    except RPCError as error:
        if error.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(
                status_code=404,
                detail="Report not found",
            ) from error

        raise HTTPException(
            status_code=503,
            detail="Report service unavailable",
        ) from error

    warehouse_code = context["warehouse_code"]

    if warehouse_code is None:
        raise HTTPException(
            status_code=409,
            detail="Report is initializing",
        )

    warehouse = get_warehouse_by_code(warehouse_code)

    if warehouse is None or not can_access_warehouse(
        user, warehouse
    ):
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    return context


@app.post("/reports", status_code=202)
async def create_report(
    request: ReportRequest,
    user: User = Depends(get_current_user),
):
    warehouse = get_warehouse_by_code(
        request.warehouse_code
    )

    if warehouse is None:
        raise HTTPException(
            status_code=404,
            detail="Warehouse not found",
        )

    if not can_access_warehouse(user, warehouse):
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    workflow_request = StockAnalysisRequest(
        user_id=user.id,
        warehouse_code=request.warehouse_code,
        sales_days=request.sales_days,
    )

    report_id = await temporal_client.start_stock_report(workflow_request)

    create_report_record(
        report_id=report_id,
        warehouse_id=warehouse.id,
        created_by=user.id,
        sales_days=request.sales_days,
    )

    logger.info(
        "Report registered | report_id=%s | warehouse=%s | user_id=%s",
        report_id,
        request.warehouse_code,
        user.id,
    )

    return {"report_id": report_id, "status": "PROCESSING"}

@app.get("/reports")
async def list_reports(
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
):
    reports = get_accessible_reports(
        user=user,
        limit=limit,
        offset=offset,
    )

    semaphore = asyncio.Semaphore(5)

    async def enrich_report(report: dict) -> dict:
        async with semaphore:
            try:
                context = await temporal_client.get_report_context(
                    report["report_id"]
                )

                return {
                    **report,
                    "status": context["status"],
                }

            except RPCError as error:
                logger.warning(
                    "Report status unavailable | report_id=%s | error=%s",
                    report["report_id"],
                    error.status,
                )

                return {
                    **report,
                    "status": "UNAVAILABLE",
                }

    results = await asyncio.gather(
        *(enrich_report(report) for report in reports)
    )

    return {
        "reports": results,
        "limit": limit,
        "offset": offset,
    }
@app.get("/reports/{report_id}")
async def read_report_status(
    report_id: str,
    user: User = Depends(get_current_user),
):
    context = await get_authorized_report(
        report_id, user
    )

    metadata = get_accessible_reports(user, limit=1, report_id=report_id)
    return {
        **(metadata[0] if metadata else {}),
        "report_id": report_id,
        **context,
    }

@app.get("/reports/{report_id}/download")
async def download_report(
    report_id: str,
    user: User = Depends(get_current_user),
):
    prefix = "stock-report-"

    if not report_id.startswith(prefix):
        raise HTTPException(404, detail="Report not found")

    try:
        if str(UUID(report_id[len(prefix):])) != report_id[len(prefix):]:
            raise ValueError("Noncanonical report ID")
    except ValueError:
        raise HTTPException(404, detail="Report not found")

    await get_authorized_report(report_id, user)

    report_path = (
        Path(__file__).resolve().parent
        / "reports"
        / f"{report_id}.pdf"
    )

    if report_path.is_symlink() or not report_path.is_file():
        raise HTTPException(404, detail="Report PDF is not available")

    return FileResponse(
        path=report_path,
        media_type="application/pdf",
        filename=f"{report_id}.pdf",
        headers={"Cache-Control": "no-store"},
    )

@app.post("/reports/{report_id}/approval", status_code=202)
async def approve_report(
    report_id: str,
    request: ApprovalRequest,
    user: User = Depends(get_current_user),
):
    if user.role not in ("country_manager", "global_manager"):
        logger.warning(
            "Report approval denied | user_id=%s | report_id=%s",
            user.id,
            report_id,
        )

        raise HTTPException(
            403,
            detail="Approval permission denied",
        )

    context = await get_authorized_report(
        report_id, user
    )

    if context["status"] != "PENDING_APPROVAL":
        raise HTTPException(
            status_code=409,
            detail="Report is not pending approval",
        )

    await temporal_client.submit_report_approval(
        report_id=report_id,
        approver_id=user.id,
        approved=request.approved,
    )

    return {
        "report_id": report_id,
        "status": "DECISION_SUBMITTED",
    }

@app.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty",
        )

    try:
        response = await run_agent(
            token=credentials.credentials,
            user_request=message,
        )

    except httpx.HTTPStatusError as error:
        if error.response.status_code == 401:
            raise HTTPException(
                status_code=401,
                detail="Session expired or invalid",
                headers={"WWW-Authenticate": "Bearer"},
            ) from error

        logger.error(
            "Agent API request failed | user_id=%s | status=%s",
            user.id,
            error.response.status_code,
        )

        raise HTTPException(
            status_code=502,
            detail="Agent service request failed",
        ) from error

    except Exception as error:
        logger.error(
            "Agent execution failed | user_id=%s | type=%s",
            user.id, type(error).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Agent execution failed",
        )

    return ChatResponse(response=response)
