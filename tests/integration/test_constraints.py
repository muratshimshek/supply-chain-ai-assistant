from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import Warehouse


def test_foreign_key():
    with SessionLocal() as session:
        warehouse = Warehouse(
            code="TEST-001",
            name="Test Warehouse",
            country_id=99999
        )

        session.add(warehouse)

        try:
            session.flush()
        except IntegrityError as error:
            print("Foreign Key validation: PASSED")
            print(error.orig)
        else:
            raise AssertionError("Foreign Key validation: FAILED")
        finally:
            session.rollback()


if __name__ == "__main__":
    test_foreign_key()