"""Authentication & session endpoints with HttpOnly cookies, refresh rotation, CSRF, MFA, and reset."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import (
    ACCESS_COOKIE,
    CSRF_COOKIE,
    REFRESH_COOKIE,
    client_ip,
    get_current_auth,
    get_current_user,
    limit_auth,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    decrypt_mfa_secret,
    encrypt_mfa_secret,
    generate_csrf_token,
    generate_opaque_token,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    hash_token,
    validate_password_policy,
    verify_dummy_password,
    verify_password,
    verify_totp_code,
)
from app.db.models import AuthToken, User, UserProfile, UserSession
from app.db.session import get_db
from app.services.audit_service import record_audit_event
from app.services.email_service import send_password_reset_email, send_verification_email

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterIn(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: SecretStr


class LoginIn(StrictModel):
    email: EmailStr
    password: SecretStr
    totp_code: str | None = Field(default=None, max_length=10)


class TokenIn(StrictModel):
    token: str = Field(min_length=10, max_length=256)


class ForgotPasswordIn(StrictModel):
    email: EmailStr


class ResetPasswordIn(StrictModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: SecretStr


class MfaVerifyIn(StrictModel):
    code: str = Field(min_length=6, max_length=6)


class MfaDisableIn(StrictModel):
    password: SecretStr
    code: str = Field(min_length=6, max_length=6)


def _user_dict(user: User) -> dict[str, object]:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "email_verified": user.email_verified,
        "mfa_enabled": user.mfa_enabled,
        "ai_consent_given": user.ai_consent_given,
    }


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str, csrf_token: str) -> None:
    settings = get_settings()
    secure = settings.effective_cookie_secure
    samesite = settings.cookie_samesite
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=settings.access_token_minutes * 60,
        path="/",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=settings.refresh_token_days * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=secure,
        samesite=samesite,
        max_age=settings.refresh_token_days * 86400,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE, path="/")
    response.headers["Cache-Control"] = "no-store"


@router.post("/register", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(limit_auth)])
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)) -> dict[str, object]:
    """Register a student account with uniform anti-enumeration response."""
    raw_password = payload.password.get_secret_value()
    policy_error = validate_password_policy(raw_password)
    if policy_error:
        raise AppError(400, "weak_password", policy_error)

    email = str(payload.email).strip().lower()
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    settings = get_settings()
    dev_verify_token: str | None = None

    if existing:
        # Mitigate account enumeration by keeping status and message uniform
        record_audit_event(
            db,
            action="auth.register.duplicate",
            actor_user_id=existing.id,
            resource_type="user",
            resource_id=str(existing.id),
            outcome="ignored",
            ip_address=client_ip(request),
        )
    else:
        user = User(
            name=payload.name.strip(),
            email=email,
            password_hash=hash_password(raw_password),
            role="student",
            email_verified=not settings.require_email_verification,
        )
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id))
        raw_token = generate_opaque_token(32)
        db.add(
            AuthToken(
                user_id=user.id,
                purpose="email_verify",
                token_hash=hash_token(raw_token),
                expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
            )
        )
        db.commit()
        record_audit_event(
            db,
            action="auth.register",
            actor_user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            ip_address=client_ip(request),
        )
        send_verification_email(to_email=email, token=raw_token)
        if settings.expose_dev_tokens and settings.app_env in ("development", "test"):
            dev_verify_token = raw_token

    result: dict[str, object] = {
        "message": "If this email is eligible, your account has been created. Please verify your email or sign in."
    }
    if dev_verify_token:
        result["dev_verification_token"] = dev_verify_token
    return result


@router.post("/verify-email", dependencies=[Depends(limit_auth)])
def verify_email(payload: TokenIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    token_row = db.execute(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(payload.token),
            AuthToken.purpose == "email_verify",
        )
    ).scalar_one_or_none()
    if not token_row or token_row.used_at is not None or _ensure_utc(token_row.expires_at) < datetime.now(timezone.utc):
        raise AppError(400, "invalid_verification_token", "Verification link is invalid or expired.")

    user = db.execute(select(User).where(User.id == token_row.user_id)).scalar_one_or_none()
    if not user:
        raise AppError(400, "invalid_verification_token", "Account not found.")

    token_row.used_at = datetime.now(timezone.utc)
    user.email_verified = True
    db.commit()
    record_audit_event(db, action="auth.email_verified", actor_user_id=user.id, ip_address=client_ip(request))
    return {"message": "Email verified successfully."}


@router.post("/login", dependencies=[Depends(limit_auth)])
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    email = str(payload.email).strip().lower()
    raw_password = payload.password.get_secret_value()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if not user or not user.is_active:
        verify_dummy_password(raw_password)
        record_audit_event(db, action="auth.login.failed", outcome="unknown_user", ip_address=client_ip(request))
        raise AppError(401, "invalid_credentials", "Invalid email or password.")

    if user.locked_until and _ensure_utc(user.locked_until) > now:
        raise AppError(423, "account_locked", "Account temporarily locked due to repeated failed attempts.")

    valid, needs_rehash = verify_password(raw_password, user.password_hash)
    if not valid:
        user.failed_login_count += 1
        if user.failed_login_count >= 5:
            user.locked_until = now + timedelta(minutes=15)
        db.commit()
        record_audit_event(
            db,
            action="auth.login.failed",
            actor_user_id=user.id,
            outcome="bad_password",
            ip_address=client_ip(request),
        )
        raise AppError(401, "invalid_credentials", "Invalid email or password.")

    settings = get_settings()
    if settings.require_email_verification and not user.email_verified:
        raise AppError(403, "email_unverified", "Please verify your email address before signing in.")

    if user.mfa_enabled:
        if not payload.totp_code or not verify_totp_code(decrypt_mfa_secret(user.mfa_secret), payload.totp_code):
            user.failed_login_count += 1
            if user.failed_login_count >= 5:
                user.locked_until = now + timedelta(minutes=15)
            db.commit()
            record_audit_event(
                db,
                action="auth.login.mfa_failed",
                actor_user_id=user.id,
                outcome="bad_totp",
                ip_address=client_ip(request),
            )
            raise AppError(401, "mfa_required", "Valid 6-digit MFA authenticator code is required.")

    user.failed_login_count = 0
    user.locked_until = None
    if needs_rehash:
        user.password_hash = hash_password(raw_password)

    session_id = str(uuid.uuid4())
    refresh_raw = generate_opaque_token(48)
    csrf_token = generate_csrf_token()
    session_row = UserSession(
        id=session_id,
        user_id=user.id,
        token_family=str(uuid.uuid4()),
        refresh_token_hash=hash_token(refresh_raw),
        user_agent=request.headers.get("user-agent", "")[:255],
        ip_address=client_ip(request),
        expires_at=now + timedelta(days=settings.refresh_token_days),
        last_used_at=now,
    )
    db.add(session_row)
    db.commit()

    access_token, _jti, expires = create_access_token(user.id, user.role, session_id)
    _set_auth_cookies(response, access_token, refresh_raw, csrf_token)
    record_audit_event(db, action="auth.login.success", actor_user_id=user.id, ip_address=client_ip(request))

    return {
        "message": "Signed in successfully.",
        "user": _user_dict(user),
        "access_token": access_token,
        "token_type": "bearer",
        "csrf_token": csrf_token,
        "expires_at": expires.isoformat(),
    }


@router.post("/refresh", dependencies=[Depends(limit_auth)])
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    raw_refresh = request.cookies.get(REFRESH_COOKIE)
    if not raw_refresh:
        raise AppError(401, "missing_refresh_token", "Refresh token missing. Please sign in.")

    now = datetime.now(timezone.utc)
    hashed = hash_token(raw_refresh)
    session_row = db.execute(select(UserSession).where(UserSession.refresh_token_hash == hashed)).scalar_one_or_none()

    if not session_row:
        raise AppError(401, "invalid_refresh_token", "Session could not be refreshed. Please sign in again.")

    # Reuse detection: revoked session presented -> revoke entire family
    if session_row.revoked_at is not None:
        db.execute(
            update(UserSession)
            .where(UserSession.token_family == session_row.token_family)
            .values(revoked_at=now)
        )
        db.commit()
        record_audit_event(
            db,
            action="auth.refresh.reuse_detected",
            actor_user_id=session_row.user_id,
            outcome="family_revoked",
            ip_address=client_ip(request),
        )
        _clear_auth_cookies(response)
        raise AppError(401, "token_reuse_detected", "Security alert: session revoked. Please sign in again.")

    if _ensure_utc(session_row.expires_at) < now:
        session_row.revoked_at = now
        db.commit()
        _clear_auth_cookies(response)
        raise AppError(401, "session_expired", "Session expired. Please sign in again.")

    user = db.execute(select(User).where(User.id == session_row.user_id)).scalar_one_or_none()
    if not user or not user.is_active:
        raise AppError(401, "account_disabled", "Account unavailable.")

    # Rotate refresh token atomically (prevents concurrent double-rotation race)
    settings = get_settings()
    upd = db.execute(
        update(UserSession)
        .where(UserSession.id == session_row.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    if upd.rowcount != 1:
        db.rollback()
        raise AppError(401, "token_reuse_detected", "Session refresh conflict. Please sign in again.")
    new_session_id = str(uuid.uuid4())
    new_refresh = generate_opaque_token(48)
    new_csrf = generate_csrf_token()
    db.add(
        UserSession(
            id=new_session_id,
            user_id=user.id,
            token_family=session_row.token_family,
            refresh_token_hash=hash_token(new_refresh),
            user_agent=request.headers.get("user-agent", "")[:255],
            ip_address=client_ip(request),
            expires_at=now + timedelta(days=settings.refresh_token_days),
            last_used_at=now,
        )
    )
    db.commit()

    access_token, _jti, expires = create_access_token(user.id, user.role, new_session_id)
    _set_auth_cookies(response, access_token, new_refresh, new_csrf)
    return {
        "user": _user_dict(user),
        "access_token": access_token,
        "token_type": "bearer",
        "csrf_token": new_csrf,
        "expires_at": expires.isoformat(),
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    auth: tuple[User, UserSession] = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user, session_row = auth
    session_row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    _clear_auth_cookies(response)
    record_audit_event(db, action="auth.logout", actor_user_id=user.id, ip_address=client_ip(request))
    return {"message": "Signed out successfully."}


@router.post("/logout-all")
def logout_all(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    now = datetime.now(timezone.utc)
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    _clear_auth_cookies(response)
    record_audit_event(db, action="auth.logout_all", actor_user_id=user.id, ip_address=client_ip(request))
    return {"message": "All active sessions have been revoked."}


@router.get("/sessions")
def list_sessions(
    auth: tuple[User, UserSession] = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    user, current = auth
    rows = db.execute(
        select(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.last_used_at.desc())
    ).scalars().all()
    return {
        "sessions": [
            {
                "id": s.id,
                "user_agent": s.user_agent,
                "ip_address": s.ip_address,
                "created_at": s.created_at.isoformat(),
                "last_used_at": s.last_used_at.isoformat(),
                "expires_at": s.expires_at.isoformat(),
                "current": s.id == current.id,
            }
            for s in rows
        ]
    }


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    session_row = db.execute(
        select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id)
    ).scalar_one_or_none()
    if not session_row:
        raise AppError(404, "session_not_found", "Session not found.")
    session_row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Session revoked."}


@router.post("/forgot-password", dependencies=[Depends(limit_auth)])
def forgot_password(payload: ForgotPasswordIn, request: Request, db: Session = Depends(get_db)) -> dict[str, object]:
    email = str(payload.email).strip().lower()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    settings = get_settings()
    dev_reset_token: str | None = None
    if user and user.is_active:
        raw_token = generate_opaque_token(32)
        db.add(
            AuthToken(
                user_id=user.id,
                purpose="password_reset",
                token_hash=hash_token(raw_token),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            )
        )
        db.commit()
        record_audit_event(db, action="auth.password_reset.requested", actor_user_id=user.id, ip_address=client_ip(request))
        send_password_reset_email(to_email=email, token=raw_token)
        if settings.expose_dev_tokens and settings.app_env in ("development", "test"):
            dev_reset_token = raw_token

    res: dict[str, object] = {
        "message": "If an account with that email exists, password reset instructions have been prepared."
    }
    if dev_reset_token:
        res["dev_reset_token"] = dev_reset_token
    return res


@router.post("/reset-password", dependencies=[Depends(limit_auth)])
def reset_password(payload: ResetPasswordIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    new_pw = payload.new_password.get_secret_value()
    policy_error = validate_password_policy(new_pw)
    if policy_error:
        raise AppError(400, "weak_password", policy_error)

    token_row = db.execute(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(payload.token),
            AuthToken.purpose == "password_reset",
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if not token_row or token_row.used_at is not None or _ensure_utc(token_row.expires_at) < now:
        raise AppError(400, "invalid_reset_token", "Password reset token is invalid or expired.")

    user = db.execute(select(User).where(User.id == token_row.user_id)).scalar_one_or_none()
    if not user:
        raise AppError(400, "invalid_reset_token", "Account not found.")

    token_row.used_at = now
    user.password_hash = hash_password(new_pw)
    user.failed_login_count = 0
    user.locked_until = None
    # Revoke all active sessions on password reset
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    record_audit_event(db, action="auth.password_reset.completed", actor_user_id=user.id, ip_address=client_ip(request))
    return {"message": "Password updated successfully. Please sign in with your new password."}


@router.get("/me")
def me(response: Response, user: User = Depends(get_current_user)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    return _user_dict(user)


@router.post("/mfa/setup", dependencies=[Depends(limit_auth)])
def mfa_setup(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    if user.mfa_enabled:
        raise AppError(400, "mfa_already_enabled", "MFA is already active. Disable it with your password and current code before re-enrolling.")
    secret = generate_totp_secret()
    user.mfa_secret = encrypt_mfa_secret(secret)
    user.mfa_enabled = False
    db.commit()
    return {
        "secret": secret,
        "otpauth_uri": get_totp_uri(secret, user.email),
        "message": "Scan this secret in your authenticator app and verify with a 6-digit code.",
    }


@router.post("/mfa/verify", dependencies=[Depends(limit_auth)])
def mfa_verify(
    payload: MfaVerifyIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if not user.mfa_secret or not verify_totp_code(decrypt_mfa_secret(user.mfa_secret), payload.code):
        raise AppError(400, "invalid_totp", "Invalid 6-digit authenticator code.")
    user.mfa_enabled = True
    db.commit()
    record_audit_event(db, action="auth.mfa.enabled", actor_user_id=user.id, ip_address=client_ip(request))
    return {"message": "Two-factor authentication (TOTP) enabled."}


@router.post("/mfa/disable", dependencies=[Depends(limit_auth)])
def mfa_disable(
    payload: MfaDisableIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    valid, _ = verify_password(payload.password.get_secret_value(), user.password_hash)
    if not valid or not verify_totp_code(decrypt_mfa_secret(user.mfa_secret), payload.code):
        raise AppError(401, "invalid_mfa_disable", "Valid password and authenticator code are required.")
    user.mfa_enabled = False
    user.mfa_secret = None
    db.commit()
    record_audit_event(db, action="auth.mfa.disabled", actor_user_id=user.id, ip_address=client_ip(request))
    return {"message": "Two-factor authentication disabled."}
