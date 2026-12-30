"""AI usage tracking, daily token budgets, and graceful degradation wrapper."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import AIUsageRecord
from app.services.ai.prompts import PROMPT_VERSION
from app.services.ai.provider import AIProvider, AIProviderError, AIResponse, estimate_cost_usd

logger = get_logger(__name__)


def get_daily_tokens_used(db: Session) -> int:
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    stmt = select(
        func.coalesce(func.sum(AIUsageRecord.prompt_tokens + AIUsageRecord.completion_tokens), 0)
    ).where(AIUsageRecord.created_at >= since)
    return int(db.execute(stmt).scalar_one() or 0)


def generate_tracked(
    db: Session,
    *,
    user_id: int | None,
    feature: str,
    system: str,
    prompt: str,
    max_tokens: int = 600,
    consent_required: bool = True,
    user_consent: bool = False,
) -> AIResponse | None:
    """Invoke AI provider with budget checks, usage logging, and graceful fallback (returns None on failure)."""
    settings = get_settings()
    if consent_required and settings.ai_provider != "mock" and not user_consent:
        logger.info("Skipping external AI call for %s: user has not granted consent", feature)
        return None

    used = get_daily_tokens_used(db)
    if used >= settings.ai_daily_token_budget:
        db.add(
            AIUsageRecord(
                user_id=user_id,
                feature=feature,
                provider=settings.ai_provider,
                model=settings.ai_model or settings.ai_provider,
                prompt_version=PROMPT_VERSION,
                status="budget_exceeded",
                error_code="daily_budget_exceeded",
            )
        )
        db.commit()
        return None

    provider = AIProvider()
    try:
        resp = provider.generate(feature=feature, system=system, prompt=prompt, max_tokens=max_tokens)
        db.add(
            AIUsageRecord(
                user_id=user_id,
                feature=feature,
                provider=resp.provider,
                model=resp.model,
                prompt_version=resp.prompt_version,
                prompt_tokens=resp.prompt_tokens,
                completion_tokens=resp.completion_tokens,
                latency_ms=resp.latency_ms,
                estimated_cost_usd=estimate_cost_usd(resp.provider, resp.prompt_tokens, resp.completion_tokens),
                status="ok",
            )
        )
        db.commit()
        return resp
    except AIProviderError as exc:
        logger.warning("AI call failed for feature=%s code=%s", feature, exc.code)
        db.add(
            AIUsageRecord(
                user_id=user_id,
                feature=feature,
                provider=settings.ai_provider,
                model=settings.ai_model or settings.ai_provider,
                prompt_version=PROMPT_VERSION,
                status="error",
                error_code=exc.code,
            )
        )
        db.commit()
        return None
