from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import AuthSession, Department, School, User
from app.security import CSRF_COOKIE, SESSION_COOKIE, hash_password, token_digest, verify_password


@pytest.fixture
def auth_client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def database():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = database
    with TestClient(app) as client:
        yield client, factory
    app.dependency_overrides.clear()
    engine.dispose()


def create_admin(factory):
    password = "admin-test-password"
    with factory.begin() as db:
        db.add(User(
            username="admin",
            email="admin@example.test",
            password_hash=hash_password(password),
            role="Administrator",
            is_active=True,
        ))
    return password


def login(client, identity, password):
    response = client.post("/api/auth/login", json={"identity":identity,"password":password})
    if response.status_code == 200:
        csrf = client.cookies.get(CSRF_COOKIE)
        assert csrf
        client.headers["X-CSRF-Token"] = csrf
    return response


def admin_login(client, password):
    response = login(client, "admin", password)
    assert response.status_code == 200, response.text


def test_password_hash_login_logout_and_session_restoration(auth_client):
    client, factory = auth_client
    password = create_admin(factory)
    with factory() as db:
        stored_hash = db.query(User).filter_by(username="admin").one().password_hash
    assert stored_hash != password
    assert verify_password(stored_hash, password)
    assert not verify_password(stored_hash, "wrong-password")

    assert login(client, "admin", "wrong-password").status_code == 401
    response = login(client, "ADMIN", password)
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "Administrator"
    session_cookie = next(value for value in response.headers.get_list("set-cookie") if SESSION_COOKIE in value)
    assert "httponly" in session_cookie.lower()
    assert "samesite=strict" in session_cookie.lower()
    assert client.get("/api/auth/me").json()["username"] == "admin"

    csrf = client.cookies.get(CSRF_COOKIE)
    response = client.post("/api/auth/logout", headers={"X-CSRF-Token":csrf})
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_registration_waits_for_admin_assignment_and_csrf_is_required(auth_client):
    client, factory = auth_client
    response = client.post("/api/auth/register", json={
        "username":"new.teacher",
        "email":"new.teacher@example.test",
        "password":"new-teacher-password",
        "role":"Administrator",
        "department_id":99,
    })
    assert response.status_code == 202
    user = response.json()["user"]
    assert user["role"] == "Teacher"
    assert user["department_id"] is None
    assert user["is_active"] is False
    assert login(client, "new.teacher", "new-teacher-password").status_code == 401

    password = create_admin(factory)
    with factory.begin() as db:
        school = School(name="School")
        db.add(school)
        db.flush()
        department = Department(school_id=school.id, name="Science")
        db.add(department)
        db.flush()
        department_id = department.id
    admin_login(client, password)
    response = client.patch(f"/api/users/{user['id']}", json={
        "role":"Teacher",
        "department_id":department_id,
        "is_active":True,
    })
    assert response.status_code == 200, response.text
    client.headers.pop("X-CSRF-Token")
    assert client.post("/api/masters/categories", json={"name":"Denied"}).status_code == 403
    response = login(client, "new.teacher", "new-teacher-password")
    assert response.status_code == 200


def test_expired_sessions_are_rejected(auth_client):
    client, factory = auth_client
    create_admin(factory)
    raw_token = "expired-test-token"
    with factory.begin() as db:
        user = db.query(User).filter_by(username="admin").one()
        db.add(AuthSession(
            user_id=user.id,
            token_hash=token_digest(raw_token),
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        ))
    client.cookies.set(SESSION_COOKIE, raw_token, path="/api")
    assert client.get("/api/auth/me").status_code == 401


def test_unauthenticated_api_requests_are_rejected(auth_client):
    client, _ = auth_client
    assert client.get("/api/items").status_code == 401
    assert client.get("/api/masters").status_code == 401
    assert client.post("/api/movements", json={"item_id":1,"quantity":1,"kind":"IN"}).status_code == 401


def test_department_roles_cannot_cross_scope_or_escalate_permissions(auth_client):
    client, factory = auth_client
    password = create_admin(factory)
    admin_login(client, password)
    school_a = client.post("/api/masters/schools", json={"name":"School A"}).json()["id"]
    school_b = client.post("/api/masters/schools", json={"name":"School B"}).json()["id"]
    department_a = client.post("/api/masters/departments", json={"name":"Science A","school_id":school_a}).json()["id"]
    department_b = client.post("/api/masters/departments", json={"name":"Science B","school_id":school_b}).json()["id"]
    category = client.post("/api/masters/categories", json={"name":"Books"}).json()["id"]
    supplier = client.post("/api/masters/suppliers", json={"name":"Supplier"}).json()["id"]
    item_a = client.post("/api/items", json={
        "sku":"BOOK-A","name":"Book A","school_id":school_a,"department_id":department_a,
        "category_id":category,"supplier_id":supplier,
    }).json()["id"]
    item_b = client.post("/api/items", json={
        "sku":"BOOK-B","name":"Book B","school_id":school_b,"department_id":department_b,
        "category_id":category,"supplier_id":supplier,
    }).json()["id"]

    credentials = {}
    for username, role, department_id in [
        ("hod.a","HOD",department_a),
        ("hod.b","HOD",department_b),
        ("teacher.a","Teacher",department_a),
        ("staff.a","Staff",department_a),
    ]:
        response = client.post("/api/users", json={
            "username":username,
            "email":f"{username}@example.test",
            "password":f"{username}-password",
            "role":role,
            "department_id":department_id,
            "is_active":True,
        })
        assert response.status_code == 201, response.text
        credentials[username] = f"{username}-password"

    assert client.post("/api/movements", json={"item_id":item_a,"quantity":20,"kind":"IN"}).status_code == 200

    assert login(client, "teacher.a", credentials["teacher.a"]).status_code == 200
    visible_items = client.get("/api/items").json()
    assert [item["id"] for item in visible_items] == [item_a]
    assert client.post("/api/items", json={"sku":"NO","name":"No","school_id":school_a,
        "department_id":department_a,"category_id":category,"supplier_id":supplier}).status_code == 403
    created = client.post("/api/requests", json={
        "item_id":item_a,"quantity":2,"reason":"Class lesson","department_id":department_b,"teacher":"spoofed",
    })
    assert created.status_code == 200, created.text
    assert created.json()["department_id"] == department_a
    assert created.json()["teacher"] == "teacher.a"
    assert client.get("/api/requests").json()[0]["id"] == created.json()["id"]
    assert client.post("/api/requests", json={"item_id":item_b,"quantity":1,"reason":"Other department"}).status_code == 404
    request_id = created.json()["id"]

    assert login(client, "hod.b", credentials["hod.b"]).status_code == 200
    assert client.post(f"/api/requests/{request_id}/decision", json={"action":"Approve"}).status_code == 404
    assert client.post(f"/api/analytics?department_id={department_a}").status_code == 404

    assert login(client, "hod.a", credentials["hod.a"]).status_code == 200
    assert [item["id"] for item in client.get("/api/items").json()] == [item_a]
    assert client.put(f"/api/items/{item_b}", json={
        "sku":"BOOK-B","name":"Book B","school_id":school_b,"department_id":department_b,
        "category_id":category,"supplier_id":supplier,
    }).status_code == 404
    assert client.post(f"/api/requests/{request_id}/decision", json={"action":"Approve"}).status_code == 200

    assert login(client, "staff.a", credentials["staff.a"]).status_code == 200
    assert client.post(f"/api/requests/{request_id}/decision", json={"action":"Issue"}).status_code == 200
    assert client.post("/api/movements", json={"item_id":item_b,"quantity":1,"kind":"IN","actor":"spoofed"}).status_code == 404
    assert client.post("/api/movements", json={"item_id":item_a,"quantity":1,"kind":"IN","actor":"spoofed"}).status_code == 200
    ledger = client.get("/api/ledger").json()
    assert all(entry["actor"] == "staff.a" for entry in ledger)

