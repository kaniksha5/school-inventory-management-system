"""Isolated HTTP workflow checks using an in-memory database."""
from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, event
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db import Base, get_db
from app.main import app
from app.models import Category, Department, Item, Ledger, School, User
from app.security import CSRF_COOKIE, hash_password
from app.forecasting import month_window
import pytest

@compiles(BigInteger, "sqlite")
def compile_bigint_for_sqlite(type_, compiler, **kwargs):
    return "INTEGER"

@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    def database():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = database
    with factory.begin() as db:
        school = School(name="Auth Fixture School")
        db.add(school)
        db.flush()
        db.add(User(
            school_id=school.id,
            username="admin",
            email="admin@example.test",
            password_hash=hash_password("test-password-123"),
            role="Administrator",
        ))
    with TestClient(app) as c:
        response = c.post("/api/auth/login", json={"identity":"admin@example.test","password":"test-password-123"})
        assert response.status_code == 200, response.text
        c.headers["X-CSRF-Token"] = c.cookies.get(CSRF_COOKIE)
        yield c, factory
    app.dependency_overrides.clear()
    engine.dispose()

def test_security_headers_and_https_only_production_hsts(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    with TestClient(app, base_url="https://testserver") as secure_client:
        response = secure_client.get("/openapi.json")
        docs_response = secure_client.get("/docs")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert response.headers["strict-transport-security"] == "max-age=31536000"
    assert "content-security-policy" not in docs_response.headers

    with TestClient(app, base_url="http://testserver") as http_client:
        http_response = http_client.get("/openapi.json")
    assert "strict-transport-security" not in http_response.headers

def test_http_workflow(client):
    c, factory = client
    def login(identity, password):
        response = c.post("/api/auth/login", json={"identity":identity,"password":password})
        assert response.status_code == 200, response.text
        c.headers["X-CSRF-Token"] = c.cookies.get(CSRF_COOKIE)
    def post(path, data, status=200):
        r = c.post("/api" + path, json=data)
        assert r.status_code == status, r.text
        return r.json()
    school = post("/masters/schools", {"name":"Test School"})["id"]
    dep = post("/masters/departments", {"name":"Science","school_id":school})["id"]
    cat = post("/masters/categories", {"name":"Equipment","school_id":school})["id"]
    supplier = post("/masters/suppliers", {"name":"Supplier","school_id":school})["id"]
    item = dict(name="Lab kit",school_id=school,category_id=cat,unit="kit",
        suppliers=[dict(supplier_id=supplier,unit_price=1)])
    item_id = post("/items", item)["id"]
    item["name"] = "Lab equipment"
    assert c.put(f"/api/items/{item_id}",json=item).status_code == 200
    unused = post("/items",{**item,"name":"Unused kit","suppliers":[]})["id"]
    assert c.delete(f"/api/items/{unused}").status_code == 200
    post("/movements",dict(item_id=item_id,quantity=20,kind="IN",department_id=dep))
    post("/movements",dict(item_id=item_id,quantity=2,kind="OUT",department_id=dep))
    post("/movements",dict(item_id=item_id,quantity=99,kind="OUT",department_id=dep),409)
    post("/users",dict(username="teacher",email="teacher@example.test",password="test-password-123",
        role="Teacher",school_id=school,department_id=dep,is_active=True),201)
    login("teacher@example.test","test-password-123")
    request = post("/requests",dict(items=[dict(item_id=item_id,quantity=12)],reason="Lesson"))["id"]
    login("admin@example.test","test-password-123")
    post(f"/requests/{request}/decision",dict(action="Approve"))
    balance = c.get("/api/items").json()[0]
    assert balance["reserved"] == 12 and balance["available"] == 6
    login("teacher@example.test","test-password-123")
    second = post("/requests",dict(items=[dict(item_id=item_id,quantity=7)],reason="Lesson"))["id"]
    login("admin@example.test","test-password-123")
    post(f"/requests/{second}/decision",dict(action="Approve"),409)
    post(f"/requests/{request}/decision",dict(action="Issue"))
    order = post("/orders",dict(school_id=school,supplier_id=supplier,
        expected=str(date.today()+timedelta(days=5)),lines=[dict(item_id=item_id,quantity=100)]))
    post(f"/orders/{order['id']}/approve",{})
    line = next(o for o in c.get("/api/orders").json() if o["id"]==order["id"])["lines"][0]["id"]
    assert post("/receipts",dict(line_id=line,quantity=40))["status"] == "Partial"
    post("/receipts",dict(line_id=line,quantity=61),409)
    assert post("/receipts",dict(line_id=line,quantity=60))["status"] == "Completed"
    assert all(r["consistent"] for r in c.get("/api/reconciliation").json())
    assert c.get(f"/api/consumption?department_id={dep}").status_code == 200
    assert c.get("/api/summary").json()["items"] == 1
    assert c.get("/api/ledger").status_code == 200
    assert c.post("/api/analytics").status_code == 200
    assert c.post("/api/masters/categories", json={"name":"Equipment","school_id":school}).status_code == 409
    assert c.get("/api/masters").status_code == 200


def test_teacher_request_hod_reservation_and_admin_issuance(client):
    c, _ = client

    def post(path, data, status=200):
        response = c.post("/api" + path, json=data)
        assert response.status_code == status, response.text
        return response.json()

    school = post("/masters/schools", {"name": "Role Workflow School"})["id"]
    department = post(
        "/masters/departments", {"name": "Science", "school_id": school}
    )["id"]
    category = post(
        "/masters/categories", {"name": "Supplies", "school_id": school}
    )["id"]
    items = [
        post(
            "/items",
            {
                "name": name,
                "school_id": school,
                "category_id": category,
                "unit": "box",
            },
        )["id"]
        for name in ("Paper", "Markers")
    ]
    post(
        "/users",
        {
            "username": "Workflow Teacher",
            "email": "workflow-teacher@example.test",
            "password": "test-password-123",
            "role": "Teacher",
            "school_id": school,
            "department_id": department,
            "is_active": True,
        },
        201,
    )
    post(
        "/users",
        {
            "username": "Workflow HOD",
            "email": "workflow-hod@example.test",
            "password": "test-password-123",
            "role": "HOD",
            "school_id": school,
            "department_id": department,
            "is_active": True,
        },
        201,
    )
    for item_id in items:
        post(
            "/movements",
            {
                "item_id": item_id,
                "quantity": 10,
                "kind": "IN",
                "department_id": department,
            },
        )

    def login(identity):
        response = c.post(
            "/api/auth/login",
            json={"identity": identity, "password": "test-password-123"},
        )
        assert response.status_code == 200, response.text
        c.headers["X-CSRF-Token"] = c.cookies.get(CSRF_COOKIE)

    login("workflow-teacher@example.test")
    teacher_items = c.get("/api/items")
    assert teacher_items.status_code == 200
    assert {item["id"] for item in teacher_items.json()} == set(items)
    request_id = post(
        "/requests",
        {
            "items": [
                {"item_id": items[0], "quantity": 4},
                {"item_id": items[1], "quantity": 3},
            ],
            "reason": "Science lesson",
        },
    )["id"]
    rejected_request_id = post(
        "/requests",
        {
            "items": [{"item_id": items[0], "quantity": 1}],
            "reason": "Extra paper",
        },
    )["id"]

    login("workflow-hod@example.test")
    department_requests = c.get("/api/requests").json()
    assert {request["id"] for request in department_requests} == {
        request_id,
        rejected_request_id,
    }
    assert c.post(
        f"/api/requests/{request_id}/decision", json={"action": "Approve"}
    ).status_code == 200
    assert c.post(
        f"/api/requests/{rejected_request_id}/decision", json={"action": "Reject"}
    ).status_code == 200
    reserved = {item["id"]: item for item in c.get("/api/items").json()}
    assert reserved[items[0]]["reserved"] == 4
    assert reserved[items[1]]["reserved"] == 3
    assert reserved[items[0]]["available"] == 6
    assert c.post(
        f"/api/requests/{request_id}/decision", json={"action": "Issue"}
    ).status_code == 403

    login("workflow-teacher@example.test")
    teacher_requests = c.get("/api/requests").json()
    statuses = {request["id"]: request["status"] for request in teacher_requests}
    assert statuses == {request_id: "Approved", rejected_request_id: "Rejected"}

    login("admin@example.test")
    post(f"/requests/{request_id}/decision", {"action": "Issue"})
    issued = {item["id"]: item for item in c.get("/api/items").json()}
    assert issued[items[0]]["on_hand"] == 6
    assert issued[items[0]]["reserved"] == 0
    assert issued[items[1]]["on_hand"] == 7
    assert issued[items[1]]["reserved"] == 0
    ledger = c.get("/api/ledger").json()
    request_movements = [
        entry for entry in ledger
        if entry["reference_type"] == "request" and entry["reference_id"] == request_id
    ]
    assert {(entry["item_id"], entry["kind"], entry["quantity"]) for entry in request_movements} == {
        (items[0], "OUT", 4),
        (items[1], "OUT", 3),
    }
    login("workflow-hod@example.test")
    assert c.get("/api/consumption").json()["departments"] == [
        {"department_id": department, "quantity": 7}
    ]
    forecasts = c.post("/api/analytics").json()
    assert {forecast["item_id"] for forecast in forecasts} == set(items)


def test_forecast_from_monthly_ledger(client, monkeypatch):
    c, factory = client
    school_id = c.get("/api/auth/me").json()["school_id"]
    _, _, months = month_window(date.today())
    with factory.begin() as db:
        department = Department(school_id=school_id,name="Forecast Department")
        category = Category(school_id=school_id,name="Forecast Category")
        db.add_all([department,category])
        db.flush()
        item = Item(
            name="Forecast item",school_id=school_id,category_id=category.id,unit="unit",
            on_hand=1000,reserved=0,
        )
        db.add(item)
        db.flush()
        item_id = item.id
        for index,month in enumerate(months):
            db.add(Ledger(
                id=index+1,school_id=school_id,item_id=item_id,department_id=department.id,
                user_id=1,kind="OUT",quantity=10+index,
                timestamp=month.to_pydatetime()+timedelta(days=2),
            ))
    r = c.post(f"/api/analytics?item_id={item_id}")
    assert r.status_code == 200
    result = r.json()[0]
    assert len(result["history"]) == 12
    assert result["history"][0]["actual"] == 10
    assert result["history"][-1]["actual"] == 21
    assert "Moving average" in result["metrics"]
    assert "Exponential smoothing" in result["metrics"]
    assert result["quantity"] >= 0
    assert result["peak_month"] == result["history"][-1]["month"]
    assert isinstance(result["unusual_months"], list)
    assert "aggregate_metrics" in result
    assert "Moving average" in result["aggregate_metrics"]
    assert "Exponential smoothing" in result["aggregate_metrics"]
    for model, aggregate in result["aggregate_metrics"].items():
        assert "global_wape" in aggregate
        assert "mean_per_item_wape" in aggregate
        assert "zero_demand_items" in aggregate
        assert "low_demand_items" in aggregate
    with factory.begin() as db:
        db.get(Item,item_id).on_hand = 0
    shortage_response = c.post(f"/api/analytics?item_id={item_id}")
    assert shortage_response.status_code == 200, shortage_response.text
    shortage = shortage_response.json()[0]
    assert shortage["shortage"] > 0
    assert shortage["shortage_period_days"] is not None
    from app import worker
    monkeypatch.setattr(worker, "Session", factory)
    task_result = worker.run_forecasts.run()
    assert [forecast["item_id"] for forecast in task_result["forecasts"]] == [item_id]
    assert "aggregate_metrics" in task_result
    assert "item_count" in task_result["aggregate_metrics"]["Moving average"]
    assert "global_wape" in task_result["aggregate_metrics"]["Moving average"]
    assert "mean_per_item_wape" in task_result["aggregate_metrics"]["Moving average"]
    assert "mean_mae" in task_result["aggregate_metrics"]["Moving average"]
    assert "zero_demand_item_count" in task_result["aggregate_metrics"]["Moving average"]
    assert "low_demand_item_count" in task_result["aggregate_metrics"]["Moving average"]

def test_directory_edit_and_scoped_consumption(client):
    c, factory = client
    school = c.post("/api/masters/schools",json={"name":"School A"}).json()["id"]
    other = c.post("/api/masters/schools",json={"name":"School B"}).json()["id"]
    dep = c.post("/api/masters/departments",json={"name":"Science","school_id":school}).json()["id"]
    cat = c.post("/api/masters/categories",json={"name":"Supplies","school_id":school}).json()["id"]
    supplier = c.post("/api/masters/suppliers",json={"name":"Supplier","school_id":school}).json()["id"]
    item = c.post("/api/items",json=dict(name="Book",school_id=school,
        category_id=cat,unit="book")).json()["id"]
    with factory.begin() as db:
        db.add(User(
            school_id=school,username="Department teacher",email="department-teacher@example.test",
            password_hash=hash_password("test-password-123"),role="Teacher",department_id=dep,
        ))
    assert c.put(f"/api/masters/departments/{dep}",json={"name":"Science","school_id":other}).status_code == 409
    updated_supplier = c.put(
        f"/api/masters/suppliers/{supplier}",json={"name":"Updated","school_id":school}
    ).json()
    assert updated_supplier["name"] == "Updated"
    c.post("/api/movements",json=dict(item_id=item,quantity=10,kind="IN",department_id=dep))
    c.post("/api/movements",json=dict(item_id=item,quantity=3,kind="OUT",department_id=dep))
    assert c.get(f"/api/consumption?school_id={other}").json()["monthly"] == []
    data = c.get(f"/api/consumption?department_id={dep}&item_id={item}").json()
    assert data["departments"] == [{"department_id":dep,"quantity":3}]

