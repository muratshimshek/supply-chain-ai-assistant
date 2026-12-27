"""Run the offline suite in a new process with a disposable SQLite database."""
import os
import runpy
import secrets
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4


def check_api(password):
    import api
    from activities import report_file
    from temporalio.exceptions import ApplicationError
    try:
        report_file("../unsafe")
    except ApplicationError as error:
        assert error.non_retryable
    else:
        raise AssertionError("Unsafe PDF path accepted")
    from fastapi.testclient import TestClient
    from repositories import get_user_by_username, get_warehouse_by_code, create_report_record

    with TestClient(api.app) as client:
        def login(name):
            response = client.post("/auth/login", json={"username": name, "password": password})
            assert response.status_code == 200
            return {"Authorization": "Bearer " + response.json()["access_token"]}

        assert client.post("/auth/login", json={"username": "murat", "password": ""}).status_code == 401
        assert client.get("/reports").status_code == 401
        invalid = client.post("/auth/login", json={"password": password})
        assert invalid.status_code == 422 and password not in invalid.text
        owner, other, manager, admin = map(login, ("murat", "ahmet", "mehmet", "david"))
        assert client.get("/auth/me", headers=owner).json()["username"] == "murat"
        context = {"warehouse_code": "TR-IST-001", "status": "PENDING_APPROVAL"}
        with patch.object(api.temporal_client, "get_report_context", return_value=context), \
             patch.object(api.temporal_client, "submit_report_approval") as signal:
            user = get_user_by_username("murat")
            for code in ["TR-IST-001", "TR-IST-001", "DE-BER-001"]:
                create_report_record("stock-report-" + str(uuid4()), get_warehouse_by_code(code).id, user.id, 30)

            def page(headers, query=""):
                return client.get("/reports" + query, headers=headers).json()["reports"]

            assert [len(page(h)) for h in [owner, other, manager, admin]] == [2, 0, 2, 3]
            first, second = [page(owner, f"?limit=1&offset={n}")[0] for n in [0, 1]]
            assert first["report_id"] != second["report_id"]
            assert first["creator_username"] == "murat"
            assert datetime.fromisoformat(first["created_at"]).utcoffset() == timedelta(0)
            url = "/reports/" + first["report_id"]
            for suffix in ["", "/download"]:
                assert client.get(url + suffix, headers=other).status_code == 403
            assert client.get(url + "/download", headers=owner).status_code == 404

            def approve(headers):
                return client.post(url + "/approval", headers=headers, json={"approved": True}).status_code

            assert approve(owner) == 403
            assert approve(manager) == 202
            for status in ["FINALIZING", "FINALIZATION_FAILED", "APPROVED"]:
                context["status"] = status
                assert approve(manager) == 409
            signal.assert_awaited_once()
        with patch.object(api, "run_agent", return_value="**Response**"):
            assert client.post("/chat", headers=owner, json={"message": "hello"}).json()["response"] == "**Response**"


def main():
    with tempfile.TemporaryDirectory() as folder:
        os.environ.update(DATABASE_URL="sqlite:///" + Path(folder, "test.db").as_posix(),
                          JWT_SECRET_KEY=secrets.token_hex(32), LOG_LEVEL="WARNING")
        from database import engine
        from document_loader import load_policy_chunks
        from policy_validator import extract_target_days
        from scripts import seed_db
        from alembic import command
        from alembic.config import Config
        from sqlalchemy import text
        config = Config("alembic.ini")
        try:
            command.upgrade(config, "ec8c987169d4")
            with engine.begin() as db:
                db.execute(text("INSERT INTO countries VALUES (100,'ZZ','Test')"))
                db.execute(text("INSERT INTO warehouses VALUES (100,'TEST','Test',100)"))
                db.execute(text("INSERT INTO products VALUES (100,'TEST','Test')"))
                db.execute(text("INSERT INTO sales VALUES (100,100,100,1,'2020-01-01')"))
            command.upgrade(config, "head")
            command.upgrade(config, "head")
            password = secrets.token_urlsafe(24)
            with patch.object(seed_db, "getpass", return_value=password) as prompt:
                for _ in range(2):
                    seed_db.seed_countries()
                    seed_db.seed_warehouses()
                    seed_db.seed_products()
                    seed_db.seed_inventory()
                    seed_db.seed_sales()
                    seed_db.seed_users()
                assert prompt.call_count == 5
            with engine.connect() as db:
                assert db.scalar(text("SELECT count(*) FROM sales")) == 601
                assert db.scalar(text("SELECT sale_reference FROM sales WHERE id=100")) == "legacy-100"
                assert not db.execute(text("PRAGMA foreign_key_check")).all()
                products = dict(db.execute(text("SELECT sku, name FROM products WHERE sku LIKE 'PRD-%'")).all())
            policies = {c["sku"]: c for c in load_policy_chunks("documents/inventory_policy.txt") if c["sku"]}
            parts = [
                ("Industrial Bearings", 30),
                ("Hydraulic Filters", 45),
                ("Drive Belts", 30),
                ("Electrical Connectors", 60),
                ("Pressure Sensors", 15),
            ]
            assert len(products) == len(policies) == len(parts)
            for i, (name, days) in enumerate(parts, 1):
                sku, policy_id = f"PRD-{i:03d}", f"POL-{i:03d}"
                assert products[sku] == name
                assert policies[sku]["id"] == policy_id
                assert policies[sku]["text"].splitlines()[0] == f"{policy_id}: {name} ({sku})"
                assert extract_target_days(policies[sku]["text"], sku) == days
            print("PASS spare parts catalog and coverage policies")
            for path in sorted(Path("tests/unit").glob("test_*.py")) + [
                Path("tests/integration/test_authorization.py"), Path("tests/integration/test_constraints.py")
            ]:
                runpy.run_module(".".join(path.with_suffix("").parts), run_name="__main__")
                print("PASS", path)
            check_api(password)
            print("PASS migrations, seeding and API (mocked Temporal and agent)")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
