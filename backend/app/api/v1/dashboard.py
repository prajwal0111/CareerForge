"""Student progress dashboard endpoint grounded purely in real user records."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import (
    CodingSubmission,
    InterviewSession,
    JobApplication,
    LearningRoadmap,
    ResumeAnalysis,
    SavedJob,
    SkillGapReport,
    User,
)
from app.db.session import get_db

router = APIRouter(prefix="/dashboard", tags=["Progress Dashboard"])


@router.get("/overview")
def dashboard_overview(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    skill_reports = db.execute(
        select(SkillGapReport).where(SkillGapReport.user_id == user.id).order_by(SkillGapReport.created_at.desc())
    ).scalars().all()
    resume_analyses = db.execute(
        select(ResumeAnalysis).where(ResumeAnalysis.user_id == user.id).order_by(ResumeAnalysis.created_at.desc())
    ).scalars().all()
    interviews = db.execute(
        select(InterviewSession).where(InterviewSession.user_id == user.id).order_by(InterviewSession.created_at.desc())
    ).scalars().all()
    submissions = db.execute(
        select(CodingSubmission).where(CodingSubmission.user_id == user.id)
    ).scalars().all()
    roadmaps = db.execute(
        select(LearningRoadmap).where(LearningRoadmap.user_id == user.id).order_by(LearningRoadmap.created_at.desc())
    ).scalars().all()
    saved_count = len(db.execute(select(SavedJob.id).where(SavedJob.user_id == user.id)).all())
    app_count = len(db.execute(select(JobApplication.id).where(JobApplication.user_id == user.id)).all())

    latest_skill = skill_reports[0].readiness_score if skill_reports else 0.0
    latest_ats = resume_analyses[0].ats_score_estimate if resume_analyses else 0.0
    scored_interviews = [iv.overall_score for iv in interviews if iv.overall_score is not None]
    avg_interview = round(sum(scored_interviews) / len(scored_interviews), 1) if scored_interviews else 0.0
    solved_unique = len({s.problem_id for s in submissions if s.passed})

    roadmap_completion = 0.0
    if roadmaps:
        rm = roadmaps[0]
        total_m = len(rm.milestones)
        done_m = sum(1 for m in rm.milestones if m.completed)
        roadmap_completion = round((done_m / max(1, total_m)) * 100.0, 1)

    readiness_components = [v for v in (latest_skill, latest_ats, avg_interview, roadmap_completion) if v > 0]
    placement_readiness = round(sum(readiness_components) / len(readiness_components), 1) if readiness_components else 0.0

    next_steps: list[dict[str, str]] = []
    if not skill_reports:
        next_steps.append({"title": "Run your first Skill Gap Analysis", "href": "/skill-analyzer"})
    if not resume_analyses:
        next_steps.append({"title": "Upload & analyze your resume (PDF/DOCX)", "href": "/resume"})
    if not roadmaps:
        next_steps.append({"title": "Generate a personalized learning roadmap", "href": "/roadmap"})
    if not interviews:
        next_steps.append({"title": "Practice a text-based mock interview", "href": "/interview"})
    if solved_unique < 3:
        next_steps.append({"title": "Solve at least 3 coding practice exercises", "href": "/coding"})
    if not next_steps:
        next_steps.append({"title": "Keep updating your roadmap and reviewing tailored jobs", "href": "/jobs"})

    return {
        "placement_readiness": placement_readiness,
        "summary": {
            "latest_skill_score": latest_skill,
            "skill_reports_count": len(skill_reports),
            "latest_ats_estimate": latest_ats,
            "resume_analyses_count": len(resume_analyses),
            "avg_interview_score": avg_interview,
            "interviews_count": len(interviews),
            "coding_solved_count": solved_unique,
            "coding_attempts_count": len(submissions),
            "roadmap_completion": roadmap_completion,
            "saved_jobs_count": saved_count,
            "applications_count": app_count,
        },
        "skill_trend": [
            {"date": r.created_at.strftime("%b %d"), "score": r.readiness_score, "career": r.career_title}
            for r in reversed(skill_reports[:12])
        ],
        "resume_trend": [
            {"date": a.created_at.strftime("%b %d"), "score": a.ats_score_estimate, "career": a.target_career}
            for a in reversed(resume_analyses[:12])
        ],
        "interview_trend": [
            {"date": iv.created_at.strftime("%b %d"), "score": iv.overall_score or 0.0, "type": iv.interview_type}
            for iv in reversed([x for x in interviews if x.overall_score is not None][:12])
        ],
        "next_steps": next_steps,
    }
