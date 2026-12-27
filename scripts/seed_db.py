from datetime import date, timedelta
from sqlalchemy import select
from security import hash_password
from getpass import getpass
from database import SessionLocal
from models import Country, Warehouse, Product, Inventory, Sale, User


def seed_countries():
    countries = [
        ("TR", "Türkiye"),
        ("DE", "Germany"),
        ("IN", "India"),
    ]

    with SessionLocal() as session:
        for code, name in countries:
            existing = session.scalar(
                select(Country).where(Country.code == code)
            )

            if existing is None:
                session.add(Country(code=code, name=name))

        session.commit()

    print("Country data seeded successfully.")


def seed_warehouses():
    warehouses = [
        ("TR-IST-001", "Istanbul Warehouse", "TR"),
        ("TR-ANK-001", "Ankara Warehouse", "TR"),
        ("DE-BER-001", "Berlin Warehouse", "DE"),
        ("IN-DEL-001", "Delhi Warehouse", "IN"),
    ]

    with SessionLocal() as session:
        for code, name, country_code in warehouses:
            country = session.scalar(
                select(Country).where(
                    Country.code == country_code
                )
            )

            if country is None:
                raise ValueError(
                    f"Country not found: {country_code}"
                )

            existing = session.scalar(
                select(Warehouse).where(Warehouse.code == code)
            )

            if existing is None:
                session.add(
                    Warehouse(
                        code=code,
                        name=name,
                        country_id=country.id
                    )
                )

        session.commit()

    print("Warehouse data seeded successfully.")


def seed_products():
    products = [
        ("PRD-001", "Industrial Bearings"),
        ("PRD-002", "Hydraulic Filters"),
        ("PRD-003", "Drive Belts"),
        ("PRD-004", "Electrical Connectors"),
        ("PRD-005", "Pressure Sensors"),
    ]

    with SessionLocal() as session:
        for sku, name in products:
            existing = session.scalar(
                select(Product).where(Product.sku == sku)
            )

            if existing is None:
                session.add(
                    Product(sku=sku, name=name)
                )

        session.commit()

    print("Product data seeded successfully.")

def seed_inventory():
    inventory_data = {
        "TR-IST-001": [200, 80, 450, 30, 120],
        "TR-ANK-001": [350, 120, 180, 90, 250],
        "DE-BER-001": [500, 250, 100, 300, 70],
        "IN-DEL-001": [150, 400, 60, 200, 350],
    }

    with SessionLocal() as session:
        for warehouse_code, quantities in inventory_data.items():
            warehouse = session.scalar(
                select(Warehouse).where(
                    Warehouse.code == warehouse_code
                )
            )

            if warehouse is None:
                raise ValueError(
                    f"Warehouse not found: {warehouse_code}"
                )

            for index, quantity in enumerate(quantities, start=1):
                sku = f"PRD-{index:03d}"

                product = session.scalar(
                    select(Product).where(Product.sku == sku)
                )

                if product is None:
                    raise ValueError(f"Product not found: {sku}")

                existing = session.scalar(
                    select(Inventory).where(
                        Inventory.warehouse_id == warehouse.id,
                        Inventory.product_id == product.id
                    )
                )

                if existing is None:
                    session.add(
                        Inventory(
                            warehouse_id=warehouse.id,
                            product_id=product.id,
                            quantity=quantity
                        )
                    )

        session.commit()

    print("Inventory data seeded successfully.")

def seed_sales(reference_date=date(2026, 12, 26)):

    daily_sales = {
        "TR-IST-001": [8, 12, 3, 15, 4],
        "TR-ANK-001": [5, 4, 7, 6, 3],
        "DE-BER-001": [10, 8, 4, 9, 6],
        "IN-DEL-001": [6, 15, 8, 5, 10],
    }

    with SessionLocal() as session:
        for warehouse_code, quantities in daily_sales.items():
            warehouse = session.scalar(
                select(Warehouse).where(
                    Warehouse.code == warehouse_code
                )
            )

            if warehouse is None:
                raise ValueError(
                    f"Warehouse not found: {warehouse_code}"
                )

            for index, quantity in enumerate(quantities, start=1):
                sku = f"PRD-{index:03d}"

                product = session.scalar(
                    select(Product).where(Product.sku == sku)
                )

                if product is None:
                    raise ValueError(f"Product not found: {sku}")

                for day in range(1, 31):
                    sale_date = reference_date - timedelta(days=day)

                    reference = (
                        f"{warehouse_code}-{sku}-{sale_date:%Y%m%d}"
                    )

                    existing = session.scalar(
                        select(Sale).where(
                            Sale.sale_reference == reference
                        )
                    )

                    if existing is None:
                        session.add(
                            Sale(
                                sale_reference=reference,
                                warehouse_id=warehouse.id,
                                product_id=product.id,
                                quantity=quantity,
                                sale_date=sale_date,
                            )
                        )

        session.commit()

    print("Sales data seeded successfully.")

def seed_users():
    users = [
        ("murat", "warehouse_manager", "TR", "TR-IST-001"),
        ("ahmet", "warehouse_manager", "TR", "TR-ANK-001"),
        ("mehmet", "country_manager", "TR", None),
        ("rahul", "warehouse_manager", "IN", "IN-DEL-001"),
        ("david", "global_manager", None, None),
    ]

    with SessionLocal() as session:
        for username, role, country_code, warehouse_code in users:
            existing = session.scalar(
                select(User).where(User.username == username)
            )

            if existing is not None:
                continue

            country = None
            warehouse = None

            if country_code is not None:
                country = session.scalar(
                    select(Country).where(Country.code == country_code)
                )

                if country is None:
                    raise ValueError(f"Country not found: {country_code}")

            if warehouse_code is not None:
                warehouse = session.scalar(
                    select(Warehouse).where(
                        Warehouse.code == warehouse_code
                    )
                )

                if warehouse is None:
                    raise ValueError(
                        f"Warehouse not found: {warehouse_code}"
                    )

                if country is None or warehouse.country_id != country.id:
                    raise ValueError("Warehouse and country mismatch.")

            password = getpass(f"Password for {username}: ")

            if len(password) < 12:
                raise ValueError("Password must be at least 12 characters.")

            session.add(
                User(
                    username=username,
                    password_hash=hash_password(password),
                    role=role,
                    country_id=country.id if country else None,
                    warehouse_id=warehouse.id if warehouse else None,
                )
            )

        session.commit()

    print("User data seeded successfully.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-date", type=date.fromisoformat, default=date(2026, 12, 26),
                        help="Exclusive end of the 30-day demo sales window (YYYY-MM-DD)")
    args = parser.parse_args()
    seed_countries()
    seed_warehouses()
    seed_products()
    seed_inventory()
    seed_sales(args.reference_date)
    seed_users()