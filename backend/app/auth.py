import re
import secrets
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import Department, School, User
from .security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    authenticate_login,
    cookie_is_secure,
    create_session,
    current_user,
    hash_password,
    require_roles,
    validate_origin,
)

router = APIRouter(prefix="/api")
ROLES = {"Administrator", "HOD", "Teacher"}
DEPARTMENT_ROLES = {"HOD", "Teacher"}
REGISTRATION_ROLE_NAMES = {
    "TEACHER": "Teacher",
    "HOD": "HOD",
    "ADMIN": "Administrator",
}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginInput(BaseModel):
    identity: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class AccountInput(BaseModel):
    username: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=150)
    password: str = Field(min_length=12, max_length=128)
    school_id: int = Field(gt=0)


class RegistrationInput(AccountInput):
    role: Literal["TEACHER", "HOD", "ADMIN"]
    department_id: int | None = Field(default=None, gt=0)


class UserCreateInput(AccountInput):
    role: str
    department_id: int | None = None
    is_active: bool = True


class UserUpdateInput(BaseModel):
    role: str
    department_id: int | None = None
    is_active: bool | None = None


def normalize_identity(username: str, email: str) -> tuple[str, str]:
    normalized_username = username.strip()
    normalized_email = email.strip().lower()
    if not normalized_username:
        raise HTTPException(422, "Full name is required")
    if not EMAIL_PATTERN.fullmatch(normalized_email):
        raise HTTPException(422, "A valid email address is required")
    return normalized_username, normalized_email


def validate_user_assignment(
    db: Session,
    role: str,
    school_id: int,
    department_id: int | None,
) -> None:
    if role not in ROLES:
        raise HTTPException(422, "Unsupported role")
    if not db.get(School, school_id):
        raise HTTPException(404, "School not found")
    if department_id is not None:
        department = db.get(Department, department_id)
        if department is None:
            raise HTTPException(404, "Department not found")
        if department.school_id != school_id:
            raise HTTPException(422, "Department must belong to the selected school")
    if role in DEPARTMENT_ROLES and department_id is None:
        raise HTTPException(422, "HOD and Teacher accounts must be assigned a department")


def public_user(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "school_id": user.school_id,
        "department_id": user.department_id,
        "is_active": True,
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


@router.get("/auth/schools")
def registration_schools(db: Session = Depends(get_db)):
    return [
        {"id": school.id, "name": school.name}
        for school in db.scalars(select(School).order_by(School.name)).all()
    ]


@router.get("/auth/schools/{school_id}/departments")
def registration_departments(school_id: int, db: Session = Depends(get_db)):
    if not db.get(School, school_id):
        raise HTTPException(404, "School not found")
    return [
        {"id": department.id, "name": department.name}
        for department in db.scalars(
            select(Department)
            .where(Department.school_id == school_id)
            .order_by(Department.name)
        ).all()
    ]


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(data: RegistrationInput, request: Request, db: Session = Depends(get_db)):
    validate_origin(request)
    username, email = normalize_identity(data.username, data.email)
    role = REGISTRATION_ROLE_NAMES[data.role]
    validate_user_assignment(db, role, data.school_id, data.department_id)
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Email is already registered")
    user = User(
        school_id=data.school_id,
        username=username,
        email=email,
        password_hash=hash_password(data.password),
        role=role,
        department_id=data.department_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"status": "active", "user": public_user(user)}


@router.post("/auth/login")
def login(data: LoginInput, request: Request, response: Response, db: Session = Depends(get_db)):
    validate_origin(request)
    user = authenticate_login(db, data.identity, data.password)
    if user is None:
        raise HTTPException(401, "Invalid email or password")
    token, _ = create_session(user, data.remember_me)
    csrf_token = secrets.token_urlsafe(32)
    set_auth_cookies(response, token, csrf_token, data.remember_me)
    return {"user": public_user(user)}


@router.get("/auth/me")
def who_am_i(user: User = Depends(current_user)):
    return public_user(user)


@router.post("/auth/logout")
def logout(
    response: Response,
    user: User = Depends(current_user),
):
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
    if not data.is_active:
        raise HTTPException(422, "The existing user schema does not support account deactivation")
    validate_user_assignment(db, data.role, data.school_id, data.department_id)
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Email is already registered")
    account = User(
        school_id=data.school_id,
        username=username,
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
        department_id=data.department_id,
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
    if data.is_active is False:
        raise HTTPException(422, "The existing user schema does not support account deactivation")
    validate_user_assignment(db, data.role, account.school_id, data.department_id)
    if account.id == user.id and data.role != "Administrator":
        other_admin = db.scalar(
            select(User.id).where(User.role == "Administrator", User.id != user.id).limit(1)
        )
        if other_admin is None:
            raise HTTPException(409, "Promote another administrator before changing your own role")
    account.role = data.role
    account.department_id = data.department_id
    db.commit()
    return public_user(account)
