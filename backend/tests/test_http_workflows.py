"""Isolated HTTP workflow checks using an in-memory database."""
from datetime import date, timedelta, datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db import Base, get_db
from app.main import app
from app.models import Ledger, User
from app.security import CSRF_COOKIE, hash_password
import pytest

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
        db.add(User(
            username="admin",
            email="admin@example.test",
            password_hash=hash_password("test-password-123"),
            role="Administrator",
            is_active=True,
        ))
    with TestClient(app) as c:
        response = c.post("/api/auth/login", json={"identity":"admin","password":"test-password-123"})
        assert response.status_code == 200, response.text
        c.headers["X-CSRF-Token"] = c.cookies.get(CSRF_COOKIE)
        yield c, factory
    app.dependency_overrides.clear()
    engine.dispose()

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
    cat = post("/masters/categories", {"name":"Equipment"})["id"]
    supplier = post("/masters/suppliers", {"name":"Supplier","lead_days":10})["id"]
    item = dict(sku="TEST-1",name="Lab kit",school_id=school,department_id=dep,category_id=cat,supplier_id=supplier)
    item_id = post("/items", item)["id"]
    item["name"] = "Lab equipment"
    assert c.put(f"/api/items/{item_id}",json=item).status_code == 200
    unused = post("/items",{**item,"sku":"TEST-2"})["id"]
    assert c.delete(f"/api/items/{unused}").status_code == 200
    post("/movements",dict(item_id=item_id,quantity=20,kind="IN",actor="Staff"))
    post("/movements",dict(item_id=item_id,quantity=2,kind="OUT",actor="Staff"))
    post("/movements",dict(item_id=item_id,quantity=99,kind="OUT",actor="Staff"),409)
    post("/users",dict(username="teacher",email="teacher@example.test",password="test-password-123",
        role="Teacher",department_id=dep,is_active=True),201)
    login("teacher","test-password-123")
    request = post("/requests",dict(teacher="Teacher",department_id=dep,item_id=item_id,quantity=12,reason="Lesson"))["id"]
    login("admin","test-password-123")
    post(f"/requests/{request}/decision",dict(action="Approve",comment="Approved"))
    balance = c.get("/api/items").json()[0]
    assert balance["reserved"] == 12 and balance["available"] == 6
    login("teacher","test-password-123")
    second = post("/requests",dict(teacher="Teacher",department_id=dep,item_id=item_id,quantity=7,reason="Lesson"))["id"]
    login("admin","test-password-123")
    post(f"/requests/{second}/decision",dict(action="Approve"),409)
    post(f"/requests/{request}/decision",dict(action="Issue"))
    order = post("/orders",dict(supplier_id=supplier,expected=str(date.today()+timedelta(days=5)),lines=[dict(item_id=item_id,quantity=100)]))
    line = next(o for o in c.get("/api/orders").json() if o["id"]==order["id"])["lines"][0]["id"]
    assert post("/receipts",dict(line_id=line,quantity=40,actor="Staff"))["status"] == "Partial"
    post("/receipts",dict(line_id=line,quantity=61,actor="Staff"),409)
    assert post("/receipts",dict(line_id=line,quantity=60,actor="Staff"))["status"] == "Completed"
    assert all(r["consistent"] for r in c.get("/api/reconciliation").json())
    assert c.get("/api/consumption").status_code == 200
    assert c.get("/api/summary").json()["items"] == 1
    assert c.get("/api/ledger").status_code == 200
    assert c.post("/api/analytics").status_code == 200
    assert c.post("/api/masters/categories", json={"name":"Equipment"}).status_code == 409
    assert c.get("/api/masters").status_code == 200

def test_forecast_from_monthly_ledger(client, monkeypatch):
    c, factory = client
    from app.models import School, Department, Category, Supplier, Item, Balance
    import pandas as pd
    with factory.begin() as db:
        db.add_all([School(id=1,name="School"),Category(id=1,name="Category"),Supplier(id=1,name="Supplier")])
        db.flush()
        db.add(Department(id=1,school_id=1,name="Department"))
        db.flush()
        db.add(Item(id=1,sku="F1",name="Item",school_id=1,department_id=1,category_id=1,supplier_id=1))
        db.flush()
        db.add(Balance(item_id=1,on_hand=1000,used=sum(range(10,22)),reserved=0))
        db.add(Ledger(item_id=1,kind="IN",quantity=1000,actor="Test"))
        start = pd.Timestamp(date.today().replace(day=1)) - pd.DateOffset(months=12)
        for n in range(12):
            db.add(Ledger(item_id=1,kind="OUT",quantity=10+n,actor="Test",
                          timestamp=(start+pd.DateOffset(months=n,days=2)).to_pydatetime().replace(tzinfo=timezone.utc)))
    r = c.post("/api/analytics?item_id=1")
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
    with factory.begin() as db:
        balance = db.get(Balance, 1)
        balance.on_hand = balance.used
    shortage = c.post("/api/analytics?item_id=1").json()[0]
    assert shortage["shortage"] > 0
    assert shortage["shortage_period_days"] is not None
    from app import worker
    monkeypatch.setattr(worker, "Session", factory)
    assert worker.run_forecasts.run() == [1]

def test_directory_edit_and_scoped_consumption(client):
    c, _ = client
    school = c.post("/api/masters/schools",json={"name":"School A"}).json()["id"]
    other = c.post("/api/masters/schools",json={"name":"School B"}).json()["id"]
    dep = c.post("/api/masters/departments",json={"name":"Science","school_id":school}).json()["id"]
    cat = c.post("/api/masters/categories",json={"name":"Supplies"}).json()["id"]
    supplier = c.post("/api/masters/suppliers",json={"name":"Supplier"}).json()["id"]
    item = c.post("/api/items",json=dict(sku="S1",name="Book",school_id=school,
        department_id=dep,category_id=cat,supplier_id=supplier)).json()["id"]
    assert c.put(f"/api/masters/departments/{dep}",json={"name":"Science","school_id":other}).status_code == 409
    assert c.put(f"/api/masters/suppliers/{supplier}",json={"name":"Updated","lead_days":7}).json()["lead_days"] == 7
    c.post("/api/movements",json=dict(item_id=item,quantity=10,kind="IN",actor="Staff"))
    c.post("/api/movements",json=dict(item_id=item,quantity=3,kind="OUT",actor="Staff"))
    assert c.get(f"/api/consumption?school_id={other}").json()["monthly"] == []
    data = c.get(f"/api/consumption?department_id={dep}&item_id={item}").json()
    assert data["departments"] == [{"department_id":dep,"quantity":3}]

