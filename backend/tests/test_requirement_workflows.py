from decimal import Decimal
from datetime import date, datetime, time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.forecasting import month_window
from app.main import app
from app.models import (
    Category,
    Department,
    Item,
    ItemSupplier,
    Ledger,
    MonthlyConsumption,
    Order,
    OrderLine,
    Receipt,
    Request,
    RequestItem,
    School,
    Supplier,
    User,
)
from app.security import CSRF_COOKIE, hash_password


@pytest.fixture
def app_client(monkeypatch):
    monkeypatch.setenv("AUTH_SECRET_KEY", "isolated-test-auth-key-for-requirements")
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory.begin() as db:
        school = School(name="Requirements School")
        db.add(school)
        db.flush()
        department = Department(school_id=school.id, name="Science")
        category = Category(school_id=school.id, name="Supplies")
        supplier = Supplier(school_id=school.id, name="Campus Supply")
        db.add_all([department, category, supplier])
        db.flush()
        db.add_all([
            User(
                school_id=school.id, department_id=None, username="Admin",
                email="admin@example.test", password_hash=hash_password("test-password-123"),
                role="Administrator",
            ),
            User(
                school_id=school.id, department_id=department.id, username="HOD",
                email="hod@example.test", password_hash=hash_password("test-password-123"),
                role="HOD",
            ),
            User(
                school_id=school.id, department_id=department.id, username="Teacher",
                email="teacher@example.test", password_hash=hash_password("test-password-123"),
                role="Teacher",
            ),
        ])
        school_id, department_id, category_id, supplier_id = (
            school.id, department.id, category.id, supplier.id
        )

    def database():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = database
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            json={"identity": "admin@example.test", "password": "test-password-123"},
        )
        assert response.status_code == 200, response.text
        client.headers["X-CSRF-Token"] = client.cookies.get(CSRF_COOKIE)
        yield client, factory, school_id, department_id, category_id, supplier_id
    app.dependency_overrides.clear()
    engine.dispose()


def switch_user(client, email):
    client.cookies.clear()
    client.headers.pop("X-CSRF-Token", None)
    response = client.post(
        "/api/auth/login",
        json={"identity": email, "password": "test-password-123"},
    )
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = client.cookies.get(CSRF_COOKIE)


def test_master_crud_supplier_links_and_dependency_guards(app_client):
    client, factory, school_id, department_id, category_id, supplier_id = app_client
    assert client.get("/api/users").status_code == 200

    duplicate = client.post(
        "/api/masters/categories",
        json={"name": " supplies ", "school_id": school_id},
    )
    assert duplicate.status_code == 409
    assert client.put(
        f"/api/masters/categories/{category_id}",
        json={"name": "Classroom supplies", "school_id": school_id},
    ).status_code == 200
    assert client.put(
        f"/api/masters/suppliers/{supplier_id}",
        json={"name": "Campus supply updated", "school_id": school_id},
    ).status_code == 200
    assert client.put(
        f"/api/masters/departments/{department_id}",
        json={"name": "Science department", "school_id": school_id},
    ).status_code == 200

    created = client.post(
        "/api/items",
        json={
            "name": "Lab paper", "school_id": school_id, "category_id": category_id,
            "unit": "ream", "lead_days": 14, "safety": 5, "reorder": 10,
            "minimum": 1, "suppliers": [{"supplier_id": supplier_id, "unit_price": "2.50"}],
        },
    )
    assert created.status_code == 200, created.text
    item_id = created.json()["id"]
    assert created.json()["suppliers"] == [{"supplier_id": supplier_id, "unit_price": 2.5}]
    assert client.delete(f"/api/items/{item_id}").status_code == 409
    duplicate_item = client.post(
        "/api/items",
        json={
            "name": " LAB PAPER ", "school_id": school_id, "category_id": category_id,
            "unit": "REAM",
        },
    )
    assert duplicate_item.status_code == 409

    invalid_supplier = client.post(
        "/api/items",
        json={
            "name": "Other paper", "school_id": school_id, "category_id": category_id,
            "unit": "ream", "suppliers": [{"supplier_id": 9999, "unit_price": 1}],
        },
    )
    assert invalid_supplier.status_code == 422

    updated = client.put(
        f"/api/items/{item_id}",
        json={
            "name": "Lab paper", "school_id": school_id, "category_id": category_id,
            "unit": "ream", "lead_days": 14, "safety": 5, "reorder": 10,
            "minimum": 1, "suppliers": [{"supplier_id": supplier_id, "unit_price": "3.25"}],
        },
    )
    assert updated.status_code == 200
    with factory() as db:
        link = db.scalar(select(ItemSupplier).where(ItemSupplier.item_id == item_id))
        assert link.unit_price == Decimal("3.25")
    with factory.begin() as db:
        order = Order(
            school_id=school_id, supplier_id=supplier_id, created_by=1,
            status="Pending", order_date=date.today(), expected=date.today(),
        )
        db.add(order)
        db.flush()
        db.add(OrderLine(order_id=order.id, item_id=item_id, quantity=2, received=0))
    cannot_unlink = client.put(
        f"/api/items/{item_id}",
        json={
            "name": "Lab paper", "school_id": school_id, "category_id": category_id,
            "unit": "ream", "suppliers": [],
        },
    )
    assert cannot_unlink.status_code == 409

    assert client.delete(f"/api/masters/categories/{category_id}").status_code == 409
    assert client.delete(f"/api/masters/suppliers/{supplier_id}").status_code == 409
    assert client.delete(f"/api/masters/departments/{department_id}").status_code == 409

    unused_category = client.post(
        "/api/masters/categories",
        json={"name": "Unused", "school_id": school_id},
    ).json()["id"]
    unused_supplier = client.post(
        "/api/masters/suppliers",
        json={"name": "Unused supplier", "school_id": school_id},
    ).json()["id"]
    unused_department = client.post(
        "/api/masters/departments",
        json={"name": "Unused department", "school_id": school_id},
    ).json()["id"]
    assert client.delete(f"/api/masters/categories/{unused_category}").status_code == 200
    assert client.delete(f"/api/masters/suppliers/{unused_supplier}").status_code == 200
    assert client.delete(f"/api/masters/departments/{unused_department}").status_code == 200
    unused_item = client.post(
        "/api/items",
        json={
            "name": "Disposable item", "school_id": school_id,
            "category_id": category_id, "unit": "box",
        },
    )
    assert unused_item.status_code == 200, unused_item.text
    assert client.delete(f"/api/items/{unused_item.json()['id']}").status_code == 200


def test_roles_are_limited_to_supported_protected_access(app_client):
    client, factory, school_id, department_id, category_id, supplier_id = app_client
    assert client.get("/api/users").status_code == 200

    item_response = client.post(
        "/api/items",
        json={
            "name": "Procurement paper", "school_id": school_id,
            "category_id": category_id, "unit": "ream",
            "suppliers": [{"supplier_id": supplier_id, "unit_price": "1.00"}],
        },
    )
    assert item_response.status_code == 200, item_response.text
    with factory.begin() as db:
        order = Order(
            school_id=school_id, supplier_id=supplier_id, created_by=1,
            status="Pending", order_date=date.today(), expected=date.today(),
        )
        db.add(order)
        db.flush()
        db.add(OrderLine(
            order_id=order.id, item_id=item_response.json()["id"],
            quantity=10, received=0,
        ))
        order_id = order.id
        other_school = School(name="Other Requirements School")
        db.add(other_school)
        db.flush()
        db.add_all([
            Category(school_id=other_school.id, name="Other category"),
            Supplier(school_id=other_school.id, name="Other supplier"),
        ])

    switch_user(client, "hod@example.test")
    masters = client.get("/api/masters")
    assert masters.status_code == 200
    assert [row["name"] for row in masters.json()["categories"]] == ["Supplies"]
    assert [row["name"] for row in masters.json()["suppliers"]] == ["Campus Supply"]
    assert client.get("/api/orders").status_code == 200
    approval = client.post(f"/api/orders/{order_id}/approve", json={})
    assert approval.status_code == 200, approval.text
    assert approval.json()["status"] == "Confirmed"
    assert client.post(
        "/api/masters/categories",
        json={"name": "Forbidden", "school_id": 1},
    ).status_code == 403
    assert client.get("/api/users").status_code == 403

    switch_user(client, "teacher@example.test")
    assert client.get("/api/masters").status_code == 200
    assert client.post(
        "/api/items",
        json={
            "name": "Unauthorized item", "school_id": school_id,
            "category_id": category_id, "unit": "box",
        },
    ).status_code == 403
    assert client.get("/api/users").status_code == 403
    assert client.get("/api/reconciliation").status_code == 403
    assert client.post("/api/analytics").status_code == 403
    assert client.post(f"/api/orders/{order_id}/approve", json={}).status_code == 403


def test_reconciliation_reports_balance_reservation_and_source_anomalies(app_client):
    client, factory, school_id, department_id, category_id, supplier_id = app_client
    with factory.begin() as db:
        item = Item(
            name="Reconcile paper", school_id=school_id, category_id=category_id,
            unit="ream", on_hand=20, reserved=3,
        )
        db.add(item)
        db.flush()
        db.add_all([
            Ledger(id=1, school_id=school_id, item_id=item.id, user_id=1,
                   kind="IN", quantity=10),
            Ledger(id=2, school_id=school_id, item_id=item.id, user_id=1,
                   kind="OUT", quantity=2),
        ])
        request = Request(
            school_id=school_id, department_id=department_id, requested_by=3,
            reason="Reserved supplies", status="Approved",
        )
        db.add(request)
        db.flush()
        db.add(RequestItem(
            request_id=request.id, item_id=item.id,
            requested_quantity=5, issued_quantity=0,
        ))
        order = Order(
            school_id=school_id, supplier_id=supplier_id, created_by=1,
            status="Partial", order_date=date.today(), expected=date.today(),
        )
        db.add(order)
        db.flush()
        line = OrderLine(order_id=order.id, item_id=item.id, quantity=4, received=4)
        db.add(line)
        db.flush()
        receipt = Receipt(line_id=line.id, quantity=2, received_by=1)
        other_receipt = Receipt(line_id=line.id, quantity=1, received_by=1)
        inconsistent_receipt = Receipt(line_id=line.id, quantity=1, received_by=1)
        db.add_all([receipt, other_receipt, inconsistent_receipt])
        db.flush()
        db.add_all([
            Ledger(
                id=3, school_id=school_id, item_id=item.id, user_id=1,
                kind="ADJUSTMENT", quantity=1, reference_type="receipt",
                reference_id=receipt.id,
            ),
            Ledger(
                id=4, school_id=school_id, item_id=item.id, user_id=1,
                kind="ADJUSTMENT", quantity=1, reference_type="receipt",
                reference_id=receipt.id,
            ),
            Ledger(
                id=5, school_id=school_id, item_id=item.id, user_id=1,
                kind="IN", quantity=2, reference_type="receipt",
                reference_id=inconsistent_receipt.id,
            ),
        ])
        item_id, receipt_id, missing_receipt_id = (
            item.id, receipt.id, other_receipt.id
        )

    response = client.get("/api/reconciliation")
    assert response.status_code == 200, response.text
    row = next(result for result in response.json() if result["item_id"] == item_id)
    assert row["expected_balance"] == 10
    assert row["recorded_balance"] == 20
    assert row["difference"] == 10
    assert row["expected_reserved"] == 5
    assert row["reserved_difference"] == -2
    assert row["status"] == "review"
    assert any(
        anomaly["type"] == "missing_receipt_ledger"
        and anomaly["reference_id"] == missing_receipt_id
        for anomaly in row["anomalies"]
    )
    assert any(
        anomaly["type"] == "duplicate_receipt_ledger"
        and anomaly["reference_id"] == receipt_id
        for anomaly in row["anomalies"]
    )
    assert any(
        anomaly["type"] == "inconsistent_receipt_ledger"
        and anomaly["reference_id"] == inconsistent_receipt.id
        for anomaly in row["anomalies"]
    )
    with factory() as db:
        assert db.get(Item, item_id).on_hand == 20
        assert db.get(Item, item_id).reserved == 3
        assert db.get(Ledger, 1) is not None


def test_historical_api_exposes_stock_movements_and_unknown_months(app_client):
    client, factory, school_id, department_id, category_id, _ = app_client
    with factory.begin() as db:
        item = Item(
            name="History paper", school_id=school_id, category_id=category_id,
            unit="ream", on_hand=100, reserved=0,
        )
        db.add(item)
        db.flush()
        _, _, months = month_window(date.today())
        missing_index = 4
        for index, month in enumerate(months):
            if index == missing_index:
                continue
            db.add(MonthlyConsumption(
                school_id=school_id, item_id=item.id, department_id=department_id,
                consumption_month=month.date(), quantity_used=index,
            ))
        db.add_all([
            Ledger(
                id=1, school_id=school_id, item_id=item.id, department_id=department_id,
                user_id=1, kind="IN", quantity=50,
                timestamp=datetime.combine(months[0].date(), time(hour=9)),
            ),
            Ledger(
                id=2, school_id=school_id, item_id=item.id, department_id=department_id,
                user_id=1, kind="OUT", quantity=7,
                timestamp=datetime.combine(months[5].date(), time(hour=9)),
            ),
        ])
        item_id = item.id

    forecast_response = client.post(f"/api/analytics?item_id={item_id}")
    assert forecast_response.status_code == 200, forecast_response.text
    forecast = forecast_response.json()[0]
    assert forecast["history_status"] == "insufficient"
    assert forecast["missing_months"] == [months[missing_index].strftime("%Y-%m")]
    assert forecast["history"][5]["source"] == "monthly_consumption"
    assert forecast["monthly_demand"] is None
    assert forecast["quantity"] is None

    history_response = client.get(f"/api/consumption?item_id={item_id}")
    assert history_response.status_code == 200, history_response.text
    data = history_response.json()
    assert {"month": months[0].strftime("%Y-%m"), "item_id": item_id,
            "department_id": department_id, "kind": "IN", "quantity": 50} in data["movements"]
    assert {"month": months[5].strftime("%Y-%m"), "item_id": item_id,
            "department_id": department_id, "kind": "OUT", "quantity": 7} in data["movements"]
    assert {"month": months[5].strftime("%Y-%m"), "quantity": 5} in data["consumption_monthly"]
