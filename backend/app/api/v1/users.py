"""User profile, privacy consent, account data export, and account deletion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.core.errors import AppError
from app.core.security import verify_password
from app.db.models import (
    CodingSubmission,
    InterviewSession,
    JobApplication,
    LearningRoadmap,
    Resume,
    ResumeAnalysis,
    SavedJob,
    SkillGapReport,
    User,
    UserProfile,
)
from app.db.session import get_db
from app.services.audit_service import record_audit_event
from app.services.storage_service import delete_private_file

router = APIRouter(prefix="/users", tags=["Users & Privacy"])


class ProfileUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    college: str | None = Field(default=None, max_length=180)
    degree: str | None = Field(default=None, max_length=120)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)
    experience_level: str | None = Field(default=None, max_length=40)
    target_career: str | None = Field(default=None, max_length=120)
    career_goals: str | None = Field(default=None, max_length=1000)
    skills: list[str] | None = Field(default=None, max_length=60)
    interests: list[str] | None = Field(default=None, max_length=40)
    weekly_study_hours: int | None = Field(default=None, ge=1, le=80)
    location_preference: str | None = Field(default=None, max_length=120)
    ai_consent_given: bool | None = None


class DeleteAccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: SecretStr


def _get_or_create_profile(db: Session, user: User) -> UserProfile:
    profile = db.execute(select(UserProfile).where(UserProfile.user_id == user.id)).scalar_one_or_none()
    if not profile:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("/profile")
def get_profile(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    p = _get_or_create_profile(db, user)
    return {
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "email_verified": user.email_verified,
            "mfa_enabled": user.mfa_enabled,
            "ai_consent_given": user.ai_consent_given,
            "created_at": user.created_at.isoformat(),
        },
        "profile": {
            "college": p.college,
            "degree": p.degree,
            "graduation_year": p.graduation_year,
            "experience_level": p.experience_level,
            "target_career": p.target_career,
            "career_goals": p.career_goals,
            "skills": p.skills,
            "interests": p.interests,
            "weekly_study_hours": p.weekly_study_hours,
            "location_preference": p.location_preference,
        },
    }


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    p = _get_or_create_profile(db, user)
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.ai_consent_given is not None:
        user.ai_consent_given = payload.ai_consent_given
    for field in (
        "college",
        "degree",
        "graduation_year",
        "experience_level",
        "target_career",
        "career_goals",
        "weekly_study_hours",
        "location_preference",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(p, field, val.strip() if isinstance(val, str) else val)
    if payload.skills is not None:
        p.skills = sorted({s.strip().lower()[:60] for s in payload.skills if s.strip()})
    if payload.interests is not None:
        p.interests = sorted({s.strip()[:60] for s in payload.interests if s.strip()})
    db.commit()
    record_audit_event(db, action="user.profile.updated", actor_user_id=user.id, ip_address=client_ip(request))
    return {"message": "Profile updated successfully."}


@router.get("/export")
def export_my_data(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    """Export all personal data belonging strictly to the authenticated user."""
    response.headers["Cache-Control"] = "no-store"
    p = _get_or_create_profile(db, user)
    skill_reports = db.execute(select(SkillGapReport).where(SkillGapReport.user_id == user.id)).scalars().all()
    resumes = db.execute(select(Resume).where(Resume.user_id == user.id)).scalars().all()
    analyses = db.execute(select(ResumeAnalysis).where(ResumeAnalysis.user_id == user.id)).scalars().all()
    roadmaps = db.execute(select(LearningRoadmap).where(LearningRoadmap.user_id == user.id)).scalars().all()
    interviews = db.execute(select(InterviewSession).where(InterviewSession.user_id == user.id)).scalars().all()
    submissions = db.execute(select(CodingSubmission).where(CodingSubmission.user_id == user.id)).scalars().all()
    saved_jobs = db.execute(select(SavedJob).where(SavedJob.user_id == user.id)).scalars().all()
    applications = db.execute(select(JobApplication).where(JobApplication.user_id == user.id)).scalars().all()

    return {
        "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "created_at": user.created_at.isoformat()},
        "profile": {
            "college": p.college,
            "degree": p.degree,
            "graduation_year": p.graduation_year,
            "target_career": p.target_career,
            "skills": p.skills,
            "interests": p.interests,
            "career_goals": p.career_goals,
        },
        "skill_gap_reports": [
            {"id": r.id, "career": r.career_title, "score": r.readiness_score, "missing": r.missing_skills, "created_at": r.created_at.isoformat()}
            for r in skill_reports
        ],
        "resumes": [
            {"id": r.id, "filename": r.original_filename, "skills": r.extracted_skills, "created_at": r.created_at.isoformat()}
            for r in resumes
        ],
        "resume_analyses": [
            {"id": a.id, "career": a.target_career, "ats_score_estimate": a.ats_score_estimate, "created_at": a.created_at.isoformat()}
            for a in analyses
        ],
        "roadmaps": [{"id": rm.id, "title": rm.title, "career": rm.target_career} for rm in roadmaps],
        "interviews": [{"id": iv.id, "type": iv.interview_type, "score": iv.overall_score} for iv in interviews],
        "coding_submissions": [{"id": s.id, "problem_id": s.problem_id, "passed": s.passed} for s in submissions],
        "saved_job_ids": [sj.job_id for sj in saved_jobs],
        "applications": [{"job_id": ap.job_id, "status": ap.status} for ap in applications],
    }


@router.delete("/account")
def delete_my_account(
    payload: DeleteAccountIn,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    valid, _ = verify_password(payload.password.get_secret_value(), user.password_hash)
    if not valid:
        raise AppError(401, "invalid_password", "Current password is incorrect.")

    # Delete private resume files from storage first
    resume_keys = db.execute(select(Resume.storage_key).where(Resume.user_id == user.id)).scalars().all()
    for key in resume_keys:
        delete_private_file(key)

    record_audit_event(db, action="user.account.deleted", actor_user_id=None, resource_type="user", resource_id=str(user.id), ip_address=client_ip(request))
    db.delete(user)
    db.commit()
    response.delete_cookie("cf_access", path="/")
    response.delete_cookie("cf_refresh", path="/api/v1/auth")
    response.delete_cookie("cf_csrf", path="/")
    return {"message": "Account and associated personal data deleted permanently."}
