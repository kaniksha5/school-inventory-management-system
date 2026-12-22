import re
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import AuthSession, Department, User
from .security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    authenticate_login,
    cookie_is_secure,
    create_session,
    current_user,
    hash_password,
    require_roles,
    token_digest,
    validate_origin,
)

router = APIRouter(prefix="/api")
ROLES = {"Administrator", "HOD", "Teacher", "Staff"}
DEPARTMENT_ROLES = {"HOD", "Teacher", "Staff"}
USERNAME_PATTERN = re.compile(r"^[a-z0-9_.-]{3,64}$")


class LoginInput(BaseModel):
    identity: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class RegistrationInput(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)


class UserCreateInput(RegistrationInput):
    role: str
    department_id: int | None = None
    is_active: bool = True


class UserUpdateInput(BaseModel):
    role: str
    department_id: int | None = None
    is_active: bool


def normalize_identity(username: str, email: str) -> tuple[str, str]:
    normalized_username = username.strip().lower()
    normalized_email = email.strip().lower()
    if not USERNAME_PATTERN.fullmatch(normalized_username):
        raise HTTPException(422, "Username must be 3-64 characters using letters, numbers, dot, underscore, or hyphen")
    if "@" not in normalized_email or normalized_email.startswith("@") or normalized_email.endswith("@"):
        raise HTTPException(422, "A valid email address is required")
    return normalized_username, normalized_email


def validate_user_assignment(db: Session, role: str, department_id: int | None, is_active: bool) -> None:
    if role not in ROLES:
        raise HTTPException(422, "Unsupported role")
    if role in DEPARTMENT_ROLES and department_id is None and is_active:
        raise HTTPException(422, "Active department users must be assigned a department")
    if department_id is not None and not db.get(Department, department_id):
        raise HTTPException(404, "Department not found")


def public_user(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "department_id": user.department_id,
        "is_active": user.is_active,
    }


def set_auth_cookies(response: Response, token: str, csrf_token: str, remember_me: bool) -> None:
    secure = cookie_is_secure()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=30 * 24 * 60 * 60 if remember_me else 8 * 60 * 60,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/api",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        max_age=30 * 24 * 60 * 60 if remember_me else 8 * 60 * 60,
        httponly=False,
        secure=secure,
        samesite="strict",
        path="/",
    )


@router.post("/auth/register", status_code=status.HTTP_202_ACCEPTED)
def register(data: RegistrationInput, request: Request, db: Session = Depends(get_db)):
    validate_origin(request)
    username, email = normalize_identity(data.username, data.email)
    if db.scalar(select(User.id).where((User.username == username) | (User.email == email))):
        raise HTTPException(409, "Username or email is already registered")
    user = User(
        username=username,
        email=email,
        password_hash=hash_password(data.password),
        role="Teacher",
        department_id=None,
        is_active=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"status": "pending_approval", "user": public_user(user)}


@router.post("/auth/login")
def login(data: LoginInput, request: Request, response: Response, db: Session = Depends(get_db)):
    validate_origin(request)
    user = authenticate_login(db, data.identity, data.password)
    if user is None:
        raise HTTPException(401, "Invalid username/email or password")
    token, _ = create_session(db, user, data.remember_me)
    csrf_token = secrets.token_urlsafe(32)
    set_auth_cookies(response, token, csrf_token, data.remember_me)
    return {"user": public_user(user)}


@router.get("/auth/me")
def who_am_i(user: User = Depends(current_user)):
    return public_user(user)


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    token = request.cookies.get(SESSION_COOKIE)
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == token_digest(token or "")))
    if session:
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, secure=cookie_is_secure(), samesite="strict")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=cookie_is_secure(), samesite="strict")
    return {"status": "logged_out"}


@router.get("/users")
def list_users(user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    return [public_user(account) for account in db.scalars(select(User).order_by(User.id)).all()]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreateInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_roles(user, "Administrator")
    username, email = normalize_identity(data.username, data.email)
    validate_user_assignment(db, data.role, data.department_id, data.is_active)
    if db.scalar(select(User.id).where((User.username == username) | (User.email == email))):
        raise HTTPException(409, "Username or email is already registered")
    account = User(
        username=username,
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
        department_id=data.department_id,
        is_active=data.is_active,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return public_user(account)


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    data: UserUpdateInput,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_roles(user, "Administrator")
    account = db.get(User, user_id)
    if account is None:
        raise HTTPException(404, "User not found")
    validate_user_assignment(db, data.role, data.department_id, data.is_active)
    if account.id == user.id and (data.role != "Administrator" or not data.is_active):
        admins = db.scalar(select(User.id).where(User.role == "Administrator", User.is_active.is_(True)).limit(2))
        if admins == user.id:
            other_admin = db.scalar(select(User.id).where(User.role == "Administrator", User.is_active.is_(True), User.id != user.id))
            if other_admin is None:
                raise HTTPException(409, "Promote another active administrator before changing your own access")
    access_changed = (
        account.role != data.role
        or account.department_id != data.department_id
        or account.is_active != data.is_active
    )
    account.role = data.role
    account.department_id = data.department_id
    account.is_active = data.is_active
    db.commit()
    if access_changed:
        for session in db.scalars(select(AuthSession).where(AuthSession.user_id == account.id, AuthSession.revoked_at.is_(None))):
            session.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return public_user(account)
