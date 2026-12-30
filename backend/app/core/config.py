"""Validated application configuration powered by Pydantic Settings."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "CareerForge API"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False

    # Database
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'careerforge.db').as_posix()}"
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=200)
    db_echo: bool = False

    # Redis (optional for rate limiting & caching)
    redis_url: str = ""

    # Authentication & Cookies
    jwt_secret: str = ""
    mfa_encryption_key: str = ""  # Optional Fernet key; if blank, derived from effective_jwt_secret
    jwt_issuer: str = "careerforge"
    jwt_audience: str = "careerforge-api"
    access_token_minutes: int = Field(default=15, ge=5, le=120)
    refresh_token_days: int = Field(default=14, ge=1, le=90)
    cookie_secure: bool | None = None
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    min_password_length: int = Field(default=12, ge=8, le=64)
    max_password_length: int = Field(default=128, ge=32, le=256)
    require_email_verification: bool = False
    expose_dev_tokens: bool = False  # Only honored in development/test

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Rate Limiting
    rate_limit_enabled: bool = True
    auth_rate_limit_per_minute: int = Field(default=20, ge=5, le=500)
    api_rate_limit_per_minute: int = Field(default=120, ge=20, le=5000)

    # File Storage (private directory; swap with S3 adapter in cloud deploys)
    storage_dir: str = str(BACKEND_DIR / "private_storage")
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=15 * 1024 * 1024)

    # AI Provider Abstraction
    ai_provider: Literal["mock", "openai", "gemini"] = "mock"
    ai_model: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    ai_timeout_seconds: int = Field(default=25, ge=5, le=120)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_daily_token_budget: int = Field(default=200_000, ge=1000, le=50_000_000)

    # Coding Sandbox Gate (MUST remain False unless an isolated sandbox service is attached)
    sandbox_enabled: bool = False
    sandbox_url: str = ""

    # Email Delivery (console for local dev/test; smtp for future production config)
    email_backend: Literal["console", "smtp"] = "console"
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True

    # Admin bootstrap (only used when explicitly set via env during seeding)
    admin_bootstrap_email: str = ""
    admin_bootstrap_password: str = ""
    admin_bootstrap_name: str = "CareerForge Admin"

    # Local persistent dev secret file (never used in prod/staging)
    _dev_secret_cache: str = ""

    @field_validator("cors_origins")
    @classmethod
    def validate_cors(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]
        if self.app_env in ("staging", "production") and "*" in origins:
            raise ValueError("Wildcard CORS origin '*' is forbidden in staging/production")
        return origins

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env in ("staging", "production")

    @property
    def effective_jwt_secret(self) -> str:
        if self.jwt_secret:
            return self.jwt_secret
        if self.app_env in ("staging", "production"):
            raise ValueError("JWT_SECRET must be set (>= 32 chars) in staging/production")
        # Persist a generated secret in dev so restarts/multi-workers share it cleanly
        secret_file = BACKEND_DIR / ".dev_jwt_secret"
        if self.app_env == "development":
            if secret_file.exists():
                val = secret_file.read_text(encoding="utf-8").strip()
                if len(val) >= 32:
                    return val
            generated = secrets.token_urlsafe(48)
            try:
                secret_file.write_text(generated, encoding="utf-8")
            except OSError:
                pass
            return generated
        # test mode: process-level deterministic ephemeral key
        if not self._dev_secret_cache:
            object.__setattr__(self, "_dev_secret_cache", secrets.token_urlsafe(48))
        return self._dev_secret_cache

    @model_validator(mode="after")
    def check_production_invariants(self) -> "Settings":
        if self.app_env in ("staging", "production"):
            if len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be at least 32 characters in staging/production")
            if self.debug:
                raise ValueError("DEBUG must be false in staging/production")
            if self.expose_dev_tokens:
                raise ValueError("EXPOSE_DEV_TOKENS must be false in staging/production")
            if self.database_url.startswith("sqlite"):
                raise ValueError("SQLite is not permitted in staging/production; use PostgreSQL")
        if self.sandbox_enabled and not self.sandbox_url.startswith(("https://", "http://")):
            raise ValueError("SANDBOX_URL must be configured when SANDBOX_ENABLED=true")
        if self.email_backend == "smtp":
            if not self.smtp_host or not self.smtp_from_email or not self.smtp_password:
                raise ValueError("SMTP_HOST, SMTP_FROM_EMAIL, and SMTP_PASSWORD are required when EMAIL_BACKEND=smtp")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
