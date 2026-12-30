"""Job recommendations (clearly labeled demo/verified), bookmarks, and application tracking."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import Job, JobApplication, SavedJob, SkillGapReport, User, UserProfile
from app.db.session import get_db

router = APIRouter(prefix="/jobs", tags=["Jobs & Applications"])


class ApplicationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern="^(interested|applied|interviewing|offer|rejected)$")
    notes: str = Field(default="", max_length=1000)


def _user_skills(db: Session, user_id: int) -> set[str]:
    skills: set[str] = set()
    profile = db.execute(select(UserProfile).where(UserProfile.user_id == user_id)).scalar_one_or_none()
    if profile and profile.skills:
        skills.update(s.lower() for s in profile.skills)
    latest = db.execute(
        select(SkillGapReport)
        .where(SkillGapReport.user_id == user_id)
        .order_by(SkillGapReport.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if latest and latest.known_skills:
        skills.update(s.lower() for s in latest.known_skills)
    return skills


@router.get("")
def list_jobs(
    response: Response,
    career: str | None = Query(default=None),
    job_type: str | None = Query(default=None),
    location: str | None = Query(default=None),
    q: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    stmt = select(Job).where(Job.is_active.is_(True))
    if career:
        stmt = stmt.where(Job.career == career)
    if job_type:
        stmt = stmt.where(Job.job_type == job_type)
    rows = db.execute(stmt.order_by(Job.created_at.desc())).scalars().all()

    skills = _user_skills(db, user.id)
    saved_ids = set(
        db.execute(select(SavedJob.job_id).where(SavedJob.user_id == user.id)).scalars().all()
    )
    apps = {
        a.job_id: {"status": a.status, "notes": a.notes}
        for a in db.execute(select(JobApplication).where(JobApplication.user_id == user.id)).scalars().all()
    }

    items = []
    for j in rows:
        if location and location.lower() not in j.location.lower():
            continue
        if q and q.lower() not in f"{j.title} {j.company} {j.description}".lower():
            continue
        req = [s.lower() for s in (j.required_skills or [])]
        matched = sorted(set(req) & skills)
        missing = sorted(set(req) - skills)
        match_pct = round((len(matched) / max(1, len(req))) * 100.0, 1) if req else 0.0
        items.append(
            {
                "id": j.id,
                "title": j.title,
                "company": j.company,
                "career": j.career,
                "job_type": j.job_type,
                "location": j.location,
                "stipend_or_ctc": j.stipend_or_ctc,
                "description": j.description,
                "required_skills": req,
                "matched_skills": matched,
                "missing_skills": missing,
                "match_score": match_pct,
                "match_explanation": (
                    f"Matches {len(matched)} of {len(req)} listed skills."
                    if req
                    else "Add skills to your profile for personalized match explanations."
                ),
                "is_demo": j.is_demo,
                "saved": j.id in saved_ids,
                "application": apps.get(j.id),
                "apply_url": j.apply_url,
            }
        )

    items.sort(key=lambda item: (item["match_score"], item["id"]), reverse=True)
    return {"jobs": items, "demo_notice": "Listings marked DEMO are sample data for portfolio demonstration only."}


@router.post("/{job_id}/bookmark")
def toggle_bookmark(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    job = db.execute(select(Job).where(Job.id == job_id, Job.is_active.is_(True))).scalar_one_or_none()
    if not job:
        raise AppError(404, "job_not_found", "Job listing not found.")
    existing = db.execute(
        select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        db.commit()
        return {"saved": False, "job_id": job_id}
    db.add(SavedJob(user_id=user.id, job_id=job_id))
    db.commit()
    return {"saved": True, "job_id": job_id}


@router.put("/{job_id}/application")
def upsert_application(
    job_id: int,
    payload: ApplicationIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    job = db.execute(select(Job).where(Job.id == job_id)).scalar_one_or_none()
    if not job:
        raise AppError(404, "job_not_found", "Job listing not found.")
    app_row = db.execute(
        select(JobApplication).where(JobApplication.user_id == user.id, JobApplication.job_id == job_id)
    ).scalar_one_or_none()
    if app_row:
        app_row.status = payload.status
        app_row.notes = payload.notes.strip()
    else:
        app_row = JobApplication(user_id=user.id, job_id=job_id, status=payload.status, notes=payload.notes.strip())
        db.add(app_row)
    db.commit()
    return {"job_id": job_id, "status": app_row.status, "notes": app_row.notes}


@router.delete("/{job_id}/application")
def delete_application(
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    app_row = db.execute(
        select(JobApplication).where(JobApplication.user_id == user.id, JobApplication.job_id == job_id)
    ).scalar_one_or_none()
    if app_row:
        db.delete(app_row)
        db.commit()
    return {"job_id": job_id, "deleted": True}
