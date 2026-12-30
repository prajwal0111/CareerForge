"""Health, liveness, and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def readiness(db: Session = Depends(get_db)) -> dict[str, object]:
    settings = get_settings()
    db.execute(text("SELECT 1"))
    return {
        "status": "ready",
        "environment": settings.app_env,
        "ai_provider": settings.ai_provider,
        "sandbox_enabled": settings.sandbox_enabled,
        "database": "connected",
    }
