from datetime import date, datetime, timezone, timedelta
from models import Report
from sqlalchemy import select, func

from database import SessionLocal
from models import Inventory, Product, Warehouse, Sale, User


def get_inventory(warehouse_code: str):
    with SessionLocal() as session:
        statement = (
            select(Product.sku, Product.name, Inventory.quantity)
            .join(Inventory, Inventory.product_id == Product.id)
            .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
            .where(Warehouse.code == warehouse_code)
            .order_by(Product.sku)
        )

        return [
            {
                "sku": row.sku,
                "name": row.name,
                "quantity": row.quantity
            }
            for row in session.execute(statement)
        ]

def get_sales(
    warehouse_code: str,
    days: int = 30,
    reference_date: date | None = None,
):
    if days <= 0:
        raise ValueError("Days must be greater than zero.")

    end_date = reference_date or date.today()
    start_date = end_date - timedelta(days=days)

    with SessionLocal() as session:
        statement = (
            select(
                Product.sku,
                Product.name,
                func.sum(Sale.quantity).label("total_sales"),
            )
            .join(Sale, Sale.product_id == Product.id)
            .join(Warehouse, Sale.warehouse_id == Warehouse.id)
            .where(
                Warehouse.code == warehouse_code,
                Sale.sale_date >= start_date,
                Sale.sale_date < end_date,
            )
            .group_by(Product.sku, Product.name)
            .order_by(Product.sku)
        )

        return [
            {
                "sku": row.sku,
                "name": row.name,
                "total_sales": row.total_sales,
            }
            for row in session.execute(statement)
        ]

def get_user_by_username(username: str) -> User | None:
    with SessionLocal() as session:
        statement = select(User).where(
            User.username == username
        )
        return session.scalar(statement)


def get_user_by_id(user_id: int) -> User | None:
    with SessionLocal() as session:
        return session.get(User, user_id)

def get_warehouse_by_code(
    warehouse_code: str
) -> Warehouse | None:
    with SessionLocal() as session:
        statement = select(Warehouse).where(
            Warehouse.code == warehouse_code
        )
        return session.scalar(statement)

def create_report_record(
    report_id: str,
    warehouse_id: int,
    created_by: int,
    sales_days: int,
) -> None:

    with SessionLocal() as session:
        report = Report(
            id=report_id,
            warehouse_id=warehouse_id,
            created_by=created_by,
            sales_days=sales_days,
            created_at=datetime.now(timezone.utc),
        )

        session.add(report)
        session.commit()

def utc_timestamp(value: datetime) -> str:
    # SQLite drops the offset on read. All report writes use UTC.
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def get_accessible_reports(
    user: User,
    limit: int = 50,
    offset: int = 0,
    report_id: str | None = None,
) -> list[dict]:

    with SessionLocal() as session:
        statement = (
            select(Report, Warehouse.code, User.username)
            .join(User, Report.created_by == User.id)
            .join(Warehouse, Report.warehouse_id == Warehouse.id)
        )

        if report_id is not None:
            statement = statement.where(Report.id == report_id)

        if user.role == "global_manager":
            if user.country_id is not None or user.warehouse_id is not None:
                return []

        elif user.role == "country_manager":
            if user.country_id is None or user.warehouse_id is not None:
                return []

            statement = statement.where(
                Warehouse.country_id == user.country_id
            )

        elif user.role == "warehouse_manager":
            if user.country_id is None or user.warehouse_id is None:
                return []

            statement = statement.where(
                Warehouse.country_id == user.country_id,
                Warehouse.id == user.warehouse_id,
            )

        else:
            return []

        statement = (
            statement
            .order_by(Report.created_at.desc(), Report.id.desc())
            .limit(limit)
            .offset(offset)
        )

        rows = session.execute(statement).all()

        return [
            {
                "report_id": report.id,
                "warehouse_code": warehouse_code,
                "created_by": report.created_by,
                "creator_username": username,
                "sales_days": report.sales_days,
                "created_at": utc_timestamp(report.created_at),
            }
            for report, warehouse_code, username in rows
        ]