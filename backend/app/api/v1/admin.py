"""Admin dashboard endpoints strictly protected by server-side RBAC."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_admin
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import (
    AIUsageRecord,
    AuditLog,
    Career,
    CodingProblem,
    CodingSubmission,
    InterviewSession,
    Job,
    LearningResource,
    ResumeAnalysis,
    SkillGapReport,
    User,
)
from app.db.session import get_db
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"], dependencies=[Depends(require_admin)])


class AdminJobIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=2, max_length=160)
    company: str = Field(min_length=2, max_length=160)
    career: str = Field(min_length=2, max_length=120)
    job_type: str = Field(default="internship", pattern="^(internship|fresher|full_time)$")
    location: str = Field(default="Remote / India", max_length=120)
    stipend_or_ctc: str = Field(default="", max_length=80)
    description: str = Field(default="", max_length=4000)
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    is_demo: bool = True


class UserRoleUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(student|admin)$")
    is_active: bool


@router.get("/overview")
def admin_overview(response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    settings = get_settings()
    users_count = db.execute(select(func.count(User.id))).scalar_one()
    reports_count = db.execute(select(func.count(SkillGapReport.id))).scalar_one()
    resumes_count = db.execute(select(func.count(ResumeAnalysis.id))).scalar_one()
    interviews_count = db.execute(select(func.count(InterviewSession.id))).scalar_one()
    submissions_count = db.execute(select(func.count(CodingSubmission.id))).scalar_one()
    open_jobs = db.execute(select(func.count(Job.id)).where(Job.is_active.is_(True))).scalar_one()
    ai_calls = db.execute(select(func.count(AIUsageRecord.id))).scalar_one()
    ai_tokens = db.execute(
        select(func.coalesce(func.sum(AIUsageRecord.prompt_tokens + AIUsageRecord.completion_tokens), 0))
    ).scalar_one()
    return {
        "system": {
            "environment": settings.app_env,
            "ai_provider": settings.ai_provider,
            "sandbox_enabled": settings.sandbox_enabled,
            "daily_token_budget": settings.ai_daily_token_budget,
        },
        "metrics": {
            "users": int(users_count or 0),
            "skill_reports": int(reports_count or 0),
            "resume_analyses": int(resumes_count or 0),
            "interviews": int(interviews_count or 0),
            "coding_submissions": int(submissions_count or 0),
            "open_jobs": int(open_jobs or 0),
            "ai_calls": int(ai_calls or 0),
            "ai_tokens_total": int(ai_tokens or 0),
        },
    }


@router.get("/users")
def admin_list_users(response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(select(User).order_by(User.created_at.desc()).limit(100)).scalars().all()
    return {
        "users": [
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "email_verified": u.email_verified,
                "mfa_enabled": u.mfa_enabled,
                "created_at": u.created_at.isoformat(),
            }
            for u in rows
        ]
    }


@router.patch("/users/{user_id}")
def admin_update_user(
    user_id: int,
    payload: UserRoleUpdateIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    target = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not target:
        raise AppError(404, "user_not_found", "User not found.")
    if target.id == admin.id and not payload.is_active:
        raise AppError(400, "cannot_disable_self", "You cannot deactivate your own admin account.")
    target.role = payload.role
    target.is_active = payload.is_active
    if not payload.is_active or payload.role != "admin":
        from datetime import datetime, timezone
        from sqlalchemy import update as sa_update
        from app.db.models import UserSession

        db.execute(
            sa_update(UserSession)
            .where(UserSession.user_id == target.id, UserSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
    db.commit()
    record_audit_event(
        db,
        action="admin.user.updated",
        actor_user_id=admin.id,
        resource_type="user",
        resource_id=str(target.id),
        ip_address=client_ip(request),
        metadata={"role": payload.role, "is_active": payload.is_active},
    )
    return {"id": target.id, "role": target.role, "is_active": target.is_active}


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def admin_create_job(
    payload: AdminJobIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    job = Job(
        title=payload.title.strip(),
        company=payload.company.strip(),
        career=payload.career.strip(),
        job_type=payload.job_type,
        location=payload.location.strip(),
        stipend_or_ctc=payload.stipend_or_ctc.strip(),
        description=payload.description.strip(),
        required_skills=[s.strip().lower() for s in payload.required_skills if s.strip()],
        is_demo=payload.is_demo,
        is_active=True,
        posted_by_id=admin.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    record_audit_event(
        db,
        action="admin.job.created",
        actor_user_id=admin.id,
        resource_type="job",
        resource_id=str(job.id),
        ip_address=client_ip(request),
    )
    return {"id": job.id, "title": job.title, "company": job.company}


@router.post("/jobs/{job_id}/close")
def admin_close_job(
    job_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    job = db.execute(select(Job).where(Job.id == job_id)).scalar_one_or_none()
    if not job:
        raise AppError(404, "job_not_found", "Job not found.")
    job.is_active = False
    db.commit()
    record_audit_event(
        db,
        action="admin.job.closed",
        actor_user_id=admin.id,
        resource_type="job",
        resource_id=str(job.id),
        ip_address=client_ip(request),
    )
    return {"id": job.id, "is_active": False}


@router.get("/datasets")
def admin_datasets(response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    return {
        "careers_count": int(db.execute(select(func.count(Career.id))).scalar_one() or 0),
        "coding_problems_count": int(db.execute(select(func.count(CodingProblem.id))).scalar_one() or 0),
        "resources_count": int(db.execute(select(func.count(LearningResource.id))).scalar_one() or 0),
    }


@router.get("/ai-usage")
def admin_ai_usage(response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(select(AIUsageRecord).order_by(AIUsageRecord.created_at.desc()).limit(100)).scalars().all()
    return {
        "records": [
            {
                "id": r.id,
                "feature": r.feature,
                "provider": r.provider,
                "model": r.model,
                "prompt_version": r.prompt_version,
                "prompt_tokens": r.prompt_tokens,
                "completion_tokens": r.completion_tokens,
                "latency_ms": r.latency_ms,
                "estimated_cost_usd": r.estimated_cost_usd,
                "status": r.status,
                "error_code": r.error_code,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/audit-logs")
def admin_audit_logs(response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)).scalars().all()
    return {
        "logs": [
            {
                "id": a.id,
                "actor_user_id": a.actor_user_id,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "outcome": a.outcome,
                "ip_address": a.ip_address,
                "correlation_id": a.correlation_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    }
