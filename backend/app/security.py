import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from .db import get_db
from .models import User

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


@dataclass(frozen=True)
class SessionClaims:
    user_id: int
    expires_at: datetime
    credential_version: str


def _auth_secret() -> bytes:
    secret = os.environ.get("AUTH_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise HTTPException(503, "Authentication signing key is not configured")
    return secret.encode("utf-8")


def _encode_segment(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode_segment(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _credential_version(password_hash: str, secret: bytes) -> str:
    return hmac.new(secret, password_hash.encode("utf-8"), hashlib.sha256).hexdigest()


def _session_token(user: User, expires_at: datetime, nonce: str) -> str:
    secret = _auth_secret()
    payload = {
        "sub": user.id,
        "exp": int(expires_at.timestamp()),
        "cred": _credential_version(user.password_hash, secret),
        "nonce": nonce,
    }
    encoded_payload = _encode_segment(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signature = _encode_segment(hmac.new(secret, encoded_payload.encode("ascii"), hashlib.sha256).digest())
    return f"{encoded_payload}.{signature}"


def _read_session_token(token: str) -> SessionClaims | None:
    if len(token) > 4096:
        return None
    try:
        encoded_payload, signature = token.split(".", 1)
        if not encoded_payload.isascii() or not signature.isascii():
            return None
        secret = _auth_secret()
        expected_signature = _encode_segment(
            hmac.new(secret, encoded_payload.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(signature, expected_signature):
            return None
        payload = json.loads(_decode_segment(encoded_payload).decode("utf-8"))
    except (ValueError, TypeError, UnicodeError, json.JSONDecodeError, binascii.Error):
        return None
    if not isinstance(payload, dict):
        return None
    user_id = payload.get("sub")
    expires = payload.get("exp")
    credential_version = payload.get("cred")
    if (
        not isinstance(user_id, int)
        or isinstance(user_id, bool)
        or user_id < 1
        or not isinstance(expires, int)
        or isinstance(expires, bool)
        or not isinstance(credential_version, str)
    ):
        return None
    return SessionClaims(
        user_id=user_id,
        expires_at=datetime.fromtimestamp(expires, timezone.utc),
        credential_version=credential_version,
    )


def cookie_is_secure() -> bool:
    default = os.environ.get("ENVIRONMENT", "").lower() == "production"
    return os.environ.get("AUTH_COOKIE_SECURE", str(default)).lower() in {"1", "true", "yes"}


def allowed_origins() -> set[str]:
    return {
        origin.strip().rstrip("/")
        for origin in os.environ.get(
            "FRONTEND_ORIGIN",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:5179,http://127.0.0.1:5179",
        ).split(",")
        if origin.strip()
    }

def allow_private_network() -> bool:
    return os.environ.get("ENVIRONMENT", "").strip().lower() not in {"production", "prod"}


def validate_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in allowed_origins():
        raise HTTPException(403, "Request origin is not allowed")


def authenticate_login(db: DbSession, identity: str, password: str) -> User | None:
    normalized = identity.strip().lower()
    matches = db.scalars(select(User).where(func.lower(User.email) == normalized).limit(2)).all()
    if len(matches) > 1:
        raise HTTPException(409, "Multiple accounts match this email. Contact your school administrator.")
    user = matches[0] if matches else None
    password_hash = user.password_hash if user else _DUMMY_PASSWORD_HASH
    valid = verify_password(password_hash, password)
    if not user or not valid:
        return None
    return user


def create_session(user: User, remember_me: bool) -> tuple[str, datetime]:
    lifetime = timedelta(days=30) if remember_me else timedelta(hours=8)
    expires_at = datetime.now(timezone.utc) + lifetime
    return _session_token(user, expires_at, secrets.token_urlsafe(16)), expires_at


def current_user(request: Request, db: DbSession = Depends(get_db)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Session"})
    claims = _read_session_token(token)
    if claims is None or claims.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(401, "Session is invalid or expired", headers={"WWW-Authenticate": "Session"})
    user = db.get(User, claims.user_id)
    if (
        user is None
        or not hmac.compare_digest(
            claims.credential_version,
            _credential_version(user.password_hash, _auth_secret()),
        )
    ):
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
