"""Adaptive personalized learning roadmap endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import (
    Career,
    CareerSkill,
    LearningResource,
    LearningRoadmap,
    RoadmapMilestone,
    Skill,
    SkillGapReport,
    User,
)
from app.db.session import get_db

router = APIRouter(prefix="/roadmaps", tags=["Learning Roadmaps"])

PREREQUISITES = {
    "machine learning": ["python", "statistics", "pandas"],
    "pandas": ["python"],
    "fastapi": ["python", "sql"],
    "react": ["html", "css", "javascript"],
    "typescript": ["javascript"],
    "docker": ["linux", "git"],
    "owasp": ["networking", "http"],
}


class GenerateRoadmapIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_career: str = Field(min_length=1, max_length=120)
    current_skills: list[str] = Field(default_factory=list, max_length=60)
    weekly_hours: int = Field(default=8, ge=2, le=60)
    experience_level: str = Field(default="beginner", max_length=40)
    timeline_weeks: int = Field(default=8, ge=2, le=52)


def _serialize(rm: LearningRoadmap) -> dict[str, object]:
    done = sum(1 for m in rm.milestones if m.completed)
    total = len(rm.milestones)
    return {
        "id": rm.id,
        "title": rm.title,
        "target_career": rm.target_career,
        "experience_level": rm.experience_level,
        "weekly_hours": rm.weekly_hours,
        "timeline_weeks": rm.timeline_weeks,
        "progress_percent": round((done / max(1, total)) * 100.0, 1),
        "completed_count": done,
        "total_milestones": total,
        "created_at": rm.created_at.isoformat(),
        "milestones": [
            {
                "id": m.id,
                "phase": m.phase,
                "week_number": m.week_number,
                "skill_name": m.skill_name,
                "title": m.title,
                "prerequisites": m.prerequisites,
                "tasks": m.tasks,
                "practical_project": m.practical_project,
                "resources": m.resources,
                "estimated_hours": m.estimated_hours,
                "completed": m.completed,
            }
            for m in rm.milestones
        ],
    }


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_roadmap(
    payload: GenerateRoadmapIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    career = db.execute(select(Career).where(Career.title == payload.target_career.strip())).scalar_one_or_none()
    if not career:
        raise AppError(404, "career_not_found", "Target career not found.")

    known = {s.strip().lower() for s in payload.current_skills if s.strip()}
    if not known:
        latest_report = db.execute(
            select(SkillGapReport)
            .where(SkillGapReport.user_id == user.id, SkillGapReport.career_title == career.title)
            .order_by(SkillGapReport.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest_report:
            known = set(latest_report.known_skills)

    req_rows = db.execute(
        select(Skill.name, CareerSkill.priority)
        .join(CareerSkill, CareerSkill.skill_id == Skill.id)
        .where(CareerSkill.career_id == career.id)
        .order_by(CareerSkill.priority, Skill.name)
    ).all()
    missing = [(name, prio) for name, prio in req_rows if name.lower() not in known]
    if not missing:
        missing = [(name, prio) for name, prio in req_rows[:4]]

    rm = LearningRoadmap(
        user_id=user.id,
        title=f"{career.title} Placement Roadmap ({payload.timeline_weeks} Weeks)",
        target_career=career.title,
        experience_level=payload.experience_level,
        weekly_hours=payload.weekly_hours,
        timeline_weeks=payload.timeline_weeks,
        current_skills=sorted(known),
    )
    db.add(rm)
    db.flush()

    for idx, (skill_name, prio) in enumerate(missing):
        phase = "Phase 1: Core Foundations" if prio == 1 else ("Phase 2: Applied Skills" if prio == 2 else "Phase 3: Portfolio & Polish")
        week = min(payload.timeline_weeks, max(1, (idx * payload.timeline_weeks // max(1, len(missing))) + 1))
        guides = db.execute(select(LearningResource).where(LearningResource.skill_name == skill_name.lower())).scalars().all()
        resources = [
            {"title": g.title, "type": g.resource_type, "summary": g.summary, "url": g.url, "estimated_hours": g.estimated_hours}
            for g in guides
        ]
        hours = min(payload.weekly_hours * 2, max(4, sum(g.estimated_hours for g in guides) or 6))
        db.add(
            RoadmapMilestone(
                roadmap_id=rm.id,
                phase=phase,
                week_number=week,
                skill_name=skill_name,
                title=f"Master {skill_name.title()} Essentials",
                prerequisites=PREREQUISITES.get(skill_name.lower(), []),
                tasks=[
                    f"Review core concepts and fundamentals of {skill_name}.",
                    f"Complete hands-on exercises targeting common placement questions in {skill_name}.",
                    "Document concise revision notes you can explain in an interview.",
                ],
                practical_project=f"Build a small verifiable mini-project demonstrating {skill_name} for {career.title}.",
                resources=resources,
                estimated_hours=hours,
            )
        )

    db.commit()
    db.refresh(rm)
    return _serialize(rm)


@router.get("")
def list_roadmaps(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(
        select(LearningRoadmap).where(LearningRoadmap.user_id == user.id).order_by(LearningRoadmap.created_at.desc())
    ).scalars().all()
    return {"roadmaps": [_serialize(rm) for rm in rows]}


@router.patch("/{roadmap_id}/milestones/{milestone_id}")
def toggle_milestone(
    roadmap_id: int,
    milestone_id: int,
    completed: bool,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    rm = db.execute(
        select(LearningRoadmap).where(LearningRoadmap.id == roadmap_id, LearningRoadmap.user_id == user.id)
    ).scalar_one_or_none()
    if not rm:
        raise AppError(404, "roadmap_not_found", "Roadmap not found.")
    m = db.execute(
        select(RoadmapMilestone).where(RoadmapMilestone.id == milestone_id, RoadmapMilestone.roadmap_id == rm.id)
    ).scalar_one_or_none()
    if not m:
        raise AppError(404, "milestone_not_found", "Milestone not found.")
    m.completed = completed
    m.completed_at = datetime.now(timezone.utc) if completed else None
    db.commit()
    db.refresh(rm)
    return _serialize(rm)


@router.delete("/{roadmap_id}")
def delete_roadmap(roadmap_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    rm = db.execute(
        select(LearningRoadmap).where(LearningRoadmap.id == roadmap_id, LearningRoadmap.user_id == user.id)
    ).scalar_one_or_none()
    if not rm:
        raise AppError(404, "roadmap_not_found", "Roadmap not found.")
    db.delete(rm)
    db.commit()
    return {"message": "Roadmap deleted."}
