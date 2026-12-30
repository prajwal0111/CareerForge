"""Security primitives: Argon2id + legacy scrypt hashing, JWTs, opaque tokens, CSRF, and TOTP MFA."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

_ARGON2 = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)

# Precomputed dummy hash for constant-time login mitigation against user enumeration
_DUMMY_HASH = _ARGON2.hash("careerforge-dummy-password-timing-guard-2026")

# Common weak passwords screened locally (no external network leak)
_COMMON_PASSWORDS = frozenset(
    {
        "password1234",
        "password12345",
        "123456789012",
        "1234567890123",
        "qwertyuiop12",
        "admin1234567",
        "welcome12345",
        "letmein12345",
        "careerforge123",
        "careerforge1234",
    }
)


def hash_password(password: str) -> str:
    return _ARGON2.hash(password)


def verify_password(password: str, stored_hash: str) -> tuple[bool, bool]:
    """Verify password against Argon2id or legacy scrypt hash.

    Returns (is_valid, needs_rehash).
    """
    if not stored_hash:
        try:
            _ARGON2.verify(_DUMMY_HASH, password)
        except (VerifyMismatchError, InvalidHashError):
            pass
        return False, False

    if stored_hash.startswith("$argon2"):
        try:
            valid = _ARGON2.verify(stored_hash, password)
            return valid, _ARGON2.check_needs_rehash(stored_hash) if valid else False
        except (VerifyMismatchError, InvalidHashError):
            return False, False

    # Backward compatibility with beta format: scrypt$<salt_hex>$<hash_hex>
    if stored_hash.startswith("scrypt$"):
        parts = stored_hash.split("$")
        if len(parts) == 3:
            try:
                salt = bytes.fromhex(parts[1])
                expected = bytes.fromhex(parts[2])
                derived = hashlib.scrypt(
                    password.encode("utf-8"),
                    salt=salt,
                    n=2**17,
                    r=8,
                    p=1,
                    dklen=len(expected),
                    maxmem=256 * 1024 * 1024,
                )
                valid = hmac.compare_digest(derived, expected)
                return valid, valid  # Always upgrade legacy scrypt to Argon2id on login
            except (ValueError, MemoryError):
                return False, False

    return False, False


def verify_dummy_password(password: str) -> None:
    try:
        _ARGON2.verify(_DUMMY_HASH, password)
    except (VerifyMismatchError, InvalidHashError):
        pass


def validate_password_policy(password: str) -> str | None:
    settings = get_settings()
    if len(password) < settings.min_password_length:
        return f"Password must be at least {settings.min_password_length} characters long."
    if len(password) > settings.max_password_length:
        return f"Password must not exceed {settings.max_password_length} characters."
    lower = password.lower()
    if lower in _COMMON_PASSWORDS:
        return "This password is too common. Choose a stronger passphrase."
    classes = sum(
        [
            any(c.islower() for c in password),
            any(c.isupper() for c in password),
            any(c.isdigit() for c in password),
            any(not c.isalnum() for c in password),
        ]
    )
    if len(password) < 16 and classes < 3:
        return "Use at least 3 character types (upper, lower, number, symbol) or a 16+ char passphrase."
    return None


def generate_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(user_id: int, role: str, session_id: str) -> tuple[str, str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_minutes)
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "sid": session_id,
        "jti": jti,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "typ": "access",
    }
    token = jwt.encode(payload, settings.effective_jwt_secret, algorithm="HS256")
    return token, jti, expires


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.effective_jwt_secret,
        algorithms=["HS256"],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["sub", "exp", "iat", "iss", "aud", "jti", "sid"]},
    )
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf_tokens(cookie_token: str | None, header_token: str | None) -> bool:
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token, header_token)


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    return pyotp.totp.TOTP(secret).provisioning_uri(name=email, issuer_name="CareerForge")


def verify_totp_code(secret: str, code: str) -> bool:
    if not secret or not code or not code.isdigit() or len(code) != 6:
        return False
    return pyotp.TOTP(secret).verify(code, valid_window=1)


def _get_mfa_fernet():
    import base64
    from cryptography.fernet import Fernet

    settings = get_settings()
    if settings.mfa_encryption_key:
        return Fernet(settings.mfa_encryption_key.encode("utf-8"))
    derived = hashlib.sha256(f"cf-mfa:{settings.effective_jwt_secret}".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt_mfa_secret(secret: str) -> str:
    if not secret:
        return ""
    if secret.startswith("enc:v1:"):
        return secret
    token = _get_mfa_fernet().encrypt(secret.encode("utf-8")).decode("utf-8")
    return f"enc:v1:{token}"


def decrypt_mfa_secret(stored: str | None) -> str:
    if not stored:
        return ""
    if not stored.startswith("enc:v1:"):
        # Transparent backward compatibility for existing unencrypted dev records
        return stored
    raw = stored[len("enc:v1:") :].encode("utf-8")
    return _get_mfa_fernet().decrypt(raw).decode("utf-8")
