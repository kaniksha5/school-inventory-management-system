import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from .db import get_db
from .models import AuthSession, User

SESSION_COOKIE = "school_inventory_session"
CSRF_COOKIE = "school_inventory_csrf"
PASSWORDS = PasswordHasher()
_DUMMY_PASSWORD_HASH = PASSWORDS.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return PASSWORDS.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return PASSWORDS.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def cookie_is_secure() -> bool:
    default = os.environ.get("ENVIRONMENT", "").lower() == "production"
    return os.environ.get("AUTH_COOKIE_SECURE", str(default)).lower() in {"1", "true", "yes"}


def allowed_origins() -> set[str]:
    return {
        origin.strip().rstrip("/")
        for origin in os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173").split(",")
        if origin.strip()
    }


def validate_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in allowed_origins():
        raise HTTPException(403, "Request origin is not allowed")


def authenticate_login(db: DbSession, identity: str, password: str) -> User | None:
    normalized = identity.strip().lower()
    user = db.scalar(select(User).where((User.username == normalized) | (User.email == normalized)))
    password_hash = user.password_hash if user else _DUMMY_PASSWORD_HASH
    valid = verify_password(password_hash, password)
    if not user or not valid or not user.is_active:
        return None
    return user


def create_session(db: DbSession, user: User, remember_me: bool) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(32)
    lifetime = timedelta(days=30) if remember_me else timedelta(hours=8)
    expires_at = datetime.now(timezone.utc) + lifetime
    db.add(AuthSession(user_id=user.id, token_hash=token_digest(token), expires_at=expires_at))
    db.commit()
    return token, expires_at


def current_user(request: Request, db: DbSession = Depends(get_db)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Session"})
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == token_digest(token)))
    now = datetime.now(timezone.utc)
    if not session or session.revoked_at is not None:
        raise HTTPException(401, "Session is invalid or expired", headers={"WWW-Authenticate": "Session"})
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(401, "Session is invalid or expired", headers={"WWW-Authenticate": "Session"})
    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Session is invalid or expired", headers={"WWW-Authenticate": "Session"})

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        validate_origin(request)
        csrf_cookie = request.cookies.get(CSRF_COOKIE, "")
        csrf_header = request.headers.get("x-csrf-token", "")
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            raise HTTPException(403, "CSRF token is missing or invalid")
    return user


def require_roles(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(403, "This account is not permitted to perform this action")


def require_department(user: User, department_id: int) -> None:
    if user.role != "Administrator" and user.department_id != department_id:
        raise HTTPException(404, "Record not found")
