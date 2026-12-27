from sqlalchemy import select

from database import SessionLocal
from models import User, Warehouse
from authorization import can_access_warehouse


def test_authorization():
    test_cases = [
        ("murat", "TR-IST-001", True),
        ("murat", "TR-ANK-001", False),
        ("murat", "DE-BER-001", False),
        ("ahmet", "TR-ANK-001", True),
        ("ahmet", "TR-IST-001", False),
        ("mehmet", "TR-IST-001", True),
        ("mehmet", "TR-ANK-001", True),
        ("mehmet", "IN-DEL-001", False),
        ("rahul", "IN-DEL-001", True),
        ("rahul", "TR-IST-001", False),
        ("david", "TR-IST-001", True),
        ("david", "DE-BER-001", True),
        ("david", "IN-DEL-001", True),
    ]

    with SessionLocal() as session:
        for username, warehouse_code, expected in test_cases:
            user = session.scalar(
                select(User).where(User.username == username)
            )

            warehouse = session.scalar(
                select(Warehouse).where(
                    Warehouse.code == warehouse_code
                )
            )

            assert user is not None
            assert warehouse is not None

            result = can_access_warehouse(user, warehouse)

            assert result == expected, (
                f"Authorization failed: {username} -> {warehouse_code}"
            )

            print(f"PASSED: {username} -> {warehouse_code}: {result}")

    print("All authorization tests passed.")

def test_edge_cases():
    warehouse = Warehouse(id=1, country_id=1)

    test_cases = [
        ("warehouse_manager", None, None),
        ("warehouse_manager", 1, None),
        ("warehouse_manager", None, 1),
        ("warehouse_manager", 2, 1),
        ("country_manager", None, None),
        ("country_manager", 1, 1),
        ("global_manager", 1, None),
        ("unknown_role", None, None),
        ("admin", None, None),
    ]

    for role, country_id, warehouse_id in test_cases:
        user = User(
            role=role,
            country_id=country_id,
            warehouse_id=warehouse_id,
        )

        result = can_access_warehouse(user, warehouse)

        assert result is False, (
            f"Unexpected access granted: {role}"
        )

        print(f"PASSED: {role}, {country_id}, {warehouse_id}")

    print("All edge case tests passed.")

if __name__ == "__main__":
    test_authorization()
    test_edge_cases()