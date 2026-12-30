"""FastAPI dependencies for authentication, CSRF, RBAC, and rate limiting."""

from __future__ import annotations

from datetime import datetime, timezone

import jwt
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limiter
from app.core.security import decode_access_token, verify_csrf_tokens
from app.db.models import User, UserSession
from app.db.session import get_db

ACCESS_COOKIE = "cf_access"
REFRESH_COOKIE = "cf_refresh"
CSRF_COOKIE = "cf_csrf"
CSRF_HEADER = "x-csrf-token"
_STATE_CHANGING = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def client_ip(request: Request) -> str:
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()[:64]
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def _extract_token(request: Request) -> tuple[str | None, bool]:
    """Return (raw_access_token, used_cookie)."""
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip(), False
    cookie_token = request.cookies.get(ACCESS_COOKIE)
    if cookie_token:
        return cookie_token, True
    return None, False


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_current_auth(request: Request, db: Session = Depends(get_db)) -> tuple[User, UserSession]:
    token, used_cookie = _extract_token(request)
    if not token:
        raise AppError(401, "not_authenticated", "Authentication required.")

    if used_cookie and request.method in _STATE_CHANGING:
        csrf_cookie = request.cookies.get(CSRF_COOKIE)
        csrf_header = request.headers.get(CSRF_HEADER)
        if not verify_csrf_tokens(csrf_cookie, csrf_header):
            raise AppError(403, "csrf_failed", "Invalid or missing CSRF token.")

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
        session_id = str(payload["sid"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise AppError(401, "invalid_token", "Session token is invalid or expired.") from exc

    session_row = db.execute(select(UserSession).where(UserSession.id == session_id)).scalar_one_or_none()
    if not session_row or session_row.user_id != user_id or session_row.revoked_at is not None:
        raise AppError(401, "session_revoked", "Session has been revoked. Please sign in again.")
    if _ensure_utc(session_row.expires_at) < datetime.now(timezone.utc):
        raise AppError(401, "session_expired", "Session has expired. Please sign in again.")

    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not user or not user.is_active:
        raise AppError(401, "account_disabled", "Account is unavailable.")

    return user, session_row


def get_current_user(auth: tuple[User, UserSession] = Depends(get_current_auth)) -> User:
    return auth[0]


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise AppError(403, "forbidden", "Administrator privileges are required.")
    return user


def limit_auth(request: Request) -> None:
    settings = get_settings()
    ip = client_ip(request)
    allowed, retry_after = rate_limiter.check(f"auth:{ip}", settings.auth_rate_limit_per_minute, 60)
    if not allowed:
        raise AppError(
            429,
            "rate_limited",
            "Too many authentication attempts. Please wait and try again.",
            headers={"Retry-After": str(retry_after)},
        )


def limit_api(request: Request) -> None:
    settings = get_settings()
    ip = client_ip(request)
    allowed, retry_after = rate_limiter.check(f"api:{ip}", settings.api_rate_limit_per_minute, 60)
    if not allowed:
        raise AppError(
            429,
            "rate_limited",
            "Rate limit exceeded. Please slow down.",
            headers={"Retry-After": str(retry_after)},
        )
