from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Department, School, User
from app.reset_password import reset_user_password
from app.security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    _session_token,
    allow_private_network,
    allowed_origins,
    hash_password,
    verify_password,
)


@pytest.fixture
def auth_client(monkeypatch):
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-only-auth-signing-key-0123456789")
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[School.__table__, Department.__table__, User.__table__],
    )
    factory = sessionmaker(engine, expire_on_commit=False)

    def database():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = database
    with TestClient(app) as client:
        yield client, factory
    app.dependency_overrides.clear()
    engine.dispose()


def create_user(factory, *, name="Ada Lovelace", email="ada@example.test", role="Administrator"):
    password = "admin-test-password"
    with factory.begin() as db:
        school = School(name="Test School")
        db.add(school)
        db.flush()
        user = User(
            school_id=school.id,
            username=name,
            email=email,
            password_hash=hash_password(password),
            role=role,
        )
        db.add(user)
        db.flush()
        return user.id, school.id, password


def login(client, identity, password):
    response = client.post(
        "/api/auth/login",
        json={"identity": identity, "password": password},
    )
    if response.status_code == 200:
        csrf = client.cookies.get(CSRF_COOKIE)
        assert csrf
        client.headers["X-CSRF-Token"] = csrf
    return response


def test_default_frontend_origins_include_vite_fallback_port(monkeypatch):
    monkeypatch.delenv("FRONTEND_ORIGIN", raising=False)
    assert allowed_origins() == {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5179",
        "http://127.0.0.1:5179",
    }


def test_vite_private_network_preflight(auth_client):
    if not allow_private_network():
        pytest.skip("Private-network preflight is disabled in production")
    client, _ = auth_client
    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
            "Access-Control-Request-Private-Network": "true",
        },
    )
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    assert response.headers["Access-Control-Allow-Private-Network"] == "true"


def test_email_login_session_restoration_and_logout(auth_client):
    client, factory = auth_client
    _, _, password = create_user(factory)
    with factory() as db:
        stored_hash = db.scalar(select(User.password_hash).where(User.email == "ada@example.test"))
    assert stored_hash != password
    assert verify_password(stored_hash, password)
    assert not verify_password(stored_hash, "wrong-password")

    assert login(client, "missing@example.test", password).status_code == 401
    response = login(client, "ADA@EXAMPLE.TEST", password)
    assert response.status_code == 200, response.text
    assert response.json()["user"]["username"] == "Ada Lovelace"
    assert response.json()["user"]["role"] == "Administrator"
    session_cookie = next(
        value for value in response.headers.get_list("set-cookie")
        if SESSION_COOKIE in value
    )
    assert "httponly" in session_cookie.lower()
    assert "samesite=strict" in session_cookie.lower()
    assert client.get("/api/auth/me").json()["email"] == "ada@example.test"

    csrf = client.cookies.get(CSRF_COOKIE)
    client.headers.pop("X-CSRF-Token")
    assert client.post("/api/auth/logout").status_code == 403
    response = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_registration_uses_school_scoped_existing_user_schema(auth_client):
    client, factory = auth_client
    _, school_id, _ = create_user(factory)
    with factory.begin() as db:
        department = Department(school_id=school_id, name="Science")
        other_school = School(name="Other School")
        db.add_all([department, other_school])
        db.flush()
        department_id = department.id
        other_school_id = other_school.id
        other_department = Department(school_id=other_school_id, name="Arts")
        db.add(other_department)
        db.flush()
        other_department_id = other_department.id

    schools = client.get("/api/auth/schools")
    assert schools.status_code == 200
    assert {"id": school_id, "name": "Test School"} in schools.json()
    departments = client.get(f"/api/auth/schools/{school_id}/departments")
    assert departments.status_code == 200
    assert {"id": department_id, "name": "Science"} in departments.json()
    assert all(item["name"] != "Arts" for item in departments.json())

    response = client.post(
        "/api/auth/register",
        json={
            "username": "New Teacher",
            "email": "teacher@example.test",
            "password": "new-teacher-password",
            "school_id": school_id,
            "department_id": department_id,
            "role": "TEACHER",
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["user"]["school_id"] == school_id
    assert response.json()["user"]["department_id"] == department_id
    assert response.json()["user"]["role"] == "Teacher"
    with factory() as db:
        created = db.scalar(select(User).where(User.email == "teacher@example.test"))
        assert created is not None
        assert created.department_id == department_id
    assert login(client, "teacher@example.test", "new-teacher-password").status_code == 200

    missing_department = client.post(
        "/api/auth/register",
        json={
            "username": "No Department",
            "email": "no-department@example.test",
            "password": "new-teacher-password",
            "school_id": school_id,
        },
    )
    assert missing_department.status_code == 422

    wrong_department = client.post(
        "/api/auth/register",
        json={
            "username": "Wrong Department",
            "email": "wrong-department@example.test",
            "password": "new-teacher-password",
            "school_id": school_id,
            "department_id": other_department_id,
        },
    )
    assert wrong_department.status_code == 422
    assert client.get("/api/auth/schools/999999/departments").status_code == 404


def test_public_registration_without_invites_and_preserves_role_access(auth_client, monkeypatch):
    from secrets import token_urlsafe
    from app.auth import RegistrationInput
    from app.security import verify_password

    client, factory = auth_client
    _, school_id, _ = create_user(factory)
    with factory.begin() as db:
        department = Department(school_id=school_id, name="Registration department")
        db.add(department)
        db.flush()
        department_id = department.id

    monkeypatch.delenv("HOD_REGISTRATION_INVITE", raising=False)
    monkeypatch.delenv("ADMIN_REGISTRATION_INVITE", raising=False)
    assert "invitation_code" not in RegistrationInput.model_fields
    role_cases = (
        ("TEACHER", "Teacher", "teacher"),
        ("HOD", "HOD", "hod"),
        ("ADMIN", "Administrator", "administrator"),
    )

    for registration_role, expected_role, prefix in role_cases:
        email = f"{prefix}-{token_urlsafe(8)}@example.test".lower()
        password = token_urlsafe(24)
        assigned_department = department_id if expected_role in ("Teacher", "HOD") else None
        response = client.post(
            "/api/auth/register",
            json={
                "username": f"Self-registered {expected_role}",
                "email": email,
                "password": password,
                "school_id": school_id,
                "department_id": assigned_department,
                "role": registration_role,
            },
        )
        assert response.status_code == 201, response.text
        public_account = response.json()["user"]
        assert public_account["role"] == expected_role
        assert "password_hash" not in public_account

        with factory() as db:
            account = db.scalar(select(User).where(User.email == email))
            assert account is not None
            assert account.password_hash != password
            assert verify_password(account.password_hash, password)

        authenticated = login(client, email, password)
        assert authenticated.status_code == 200, authenticated.text
        assert authenticated.json()["user"]["role"] == expected_role
        assert client.get("/api/auth/me").json()["role"] == expected_role
        expected_user_list_status = 200 if expected_role == "Administrator" else 403
        assert client.get("/api/users").status_code == expected_user_list_status




def test_password_reset_invalidates_existing_stateless_sessions(auth_client):
    client, factory = auth_client
    _, _, password = create_user(factory)
    assert login(client, "ada@example.test", password).status_code == 200
    with factory.begin() as db:
        assert reset_user_password(db, "ADA@EXAMPLE.TEST", "new-admin-password") == "Ada Lovelace"

    assert client.get("/api/auth/me").status_code == 401
    assert login(client, "ada@example.test", password).status_code == 401
    assert login(client, "ada@example.test", "new-admin-password").status_code == 200


def test_expired_signed_session_is_rejected(auth_client):
    client, factory = auth_client
    user_id, _, _ = create_user(factory)
    with factory() as db:
        user = db.get(User, user_id)
        expired = _session_token(
            user,
            datetime.now(timezone.utc) - timedelta(minutes=1),
            "expired-test-nonce",
        )
    client.cookies.set(SESSION_COOKIE, expired, path="/api")
    assert client.get("/api/auth/me").status_code == 401


def test_login_requires_a_configured_signing_key(auth_client, monkeypatch):
    client, factory = auth_client
    _, _, password = create_user(factory)
    monkeypatch.delenv("AUTH_SECRET_KEY")
    response = login(client, "ada@example.test", password)
    assert response.status_code == 503
    assert response.json()["detail"] == "Authentication signing key is not configured"


def test_unauthenticated_api_requests_are_rejected(auth_client):
    client, _ = auth_client
    assert client.get("/api/items").status_code == 401
    assert client.get("/api/masters").status_code == 401
    assert client.post("/api/movements", json={"item_id": 1, "quantity": 1, "kind": "IN"}).status_code == 401
