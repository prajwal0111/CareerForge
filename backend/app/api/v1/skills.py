"""Careers catalog and deterministic skill-gap analysis endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import Career, CareerSkill, Skill, SkillGapReport, User
from app.db.session import get_db
from app.services.ai.prompts import SKILL_GAP_SYSTEM, delimit_untrusted
from app.services.ai.tracker import generate_tracked

router = APIRouter(prefix="/skills", tags=["Skill Gap Analysis"])


class SkillAnalyzeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    career: str = Field(min_length=1, max_length=120)
    skills: list[str] = Field(min_length=1, max_length=100)
    use_ai: bool = False


def _normalize_skill(raw: str, alias_map: dict[str, str]) -> str:
    clean = " ".join(raw.strip().lower().split())[:60]
    return alias_map.get(clean, clean)


def _build_alias_map(db: Session) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for s in db.execute(select(Skill)).scalars().all():
        mapping[s.name.lower()] = s.name.lower()
        for alias in s.aliases or []:
            mapping[alias.lower()] = s.name.lower()
    return mapping


@router.get("/careers")
def list_careers(db: Session = Depends(get_db)) -> dict[str, object]:
    careers = db.execute(select(Career).where(Career.is_active.is_(True)).order_by(Career.title)).scalars().all()
    out = []
    for c in careers:
        rows = db.execute(
            select(Skill.name, CareerSkill.priority)
            .join(CareerSkill, CareerSkill.skill_id == Skill.id)
            .where(CareerSkill.career_id == c.id)
            .order_by(CareerSkill.priority, Skill.name)
        ).all()
        out.append(
            {
                "id": c.id,
                "slug": c.slug,
                "title": c.title,
                "description": c.description,
                "required_skills": [{"name": r[0], "priority": r[1]} for r in rows],
            }
        )
    return {"careers": out}


@router.post("/analyze", status_code=status.HTTP_201_CREATED)
def analyze_skills(
    payload: SkillAnalyzeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    career = db.execute(
        select(Career).where(Career.title == payload.career.strip(), Career.is_active.is_(True))
    ).scalar_one_or_none()
    if not career:
        raise AppError(404, "career_not_found", "Selected target career was not found.")

    alias_map = _build_alias_map(db)
    known = sorted({_normalize_skill(s, alias_map) for s in payload.skills if s.strip()})
    if not known:
        raise AppError(400, "empty_skills", "Enter at least one valid skill.")

    req_rows = db.execute(
        select(Skill.name, CareerSkill.priority)
        .join(CareerSkill, CareerSkill.skill_id == Skill.id)
        .where(CareerSkill.career_id == career.id)
    ).all()
    req_map = {r[0].lower(): int(r[1]) for r in req_rows}
    req_set = set(req_map.keys())
    known_set = set(known)

    matching = sorted(known_set & req_set)
    missing = sorted(req_set - known_set, key=lambda s: (req_map[s], s))
    extra = sorted(known_set - req_set)

    # Weighted readiness score: core (3), important (2), bonus (1)
    weights = {1: 3.0, 2: 2.0, 3: 1.0}
    total_weight = sum(weights.get(p, 1.0) for p in req_map.values())
    matched_weight = sum(weights.get(req_map[s], 1.0) for s in matching)
    score = round((matched_weight / max(1.0, total_weight)) * 100.0, 1)

    priority_recs = [
        {
            "skill": s,
            "priority": "core" if req_map[s] == 1 else ("important" if req_map[s] == 2 else "bonus"),
            "reason": f"Required { 'core' if req_map[s] == 1 else 'supporting' } competency for {career.title}.",
        }
        for s in missing
    ]

    ai_explanation: str | None = None
    ai_provider_used = "deterministic"
    if payload.use_ai:
        prompt = (
            f"Target career: {career.title}\n"
            f"Readiness score: {score}%\n"
            f"Matching: {delimit_untrusted('matching', ', '.join(matching), 500)}\n"
            f"Missing: {delimit_untrusted('missing', ', '.join(missing), 500)}"
        )
        ai_resp = generate_tracked(
            db,
            user_id=user.id,
            feature="skill_gap_explain",
            system=SKILL_GAP_SYSTEM,
            prompt=prompt,
            max_tokens=400,
            consent_required=True,
            user_consent=user.ai_consent_given,
        )
        if ai_resp:
            ai_explanation = ai_resp.text
            ai_provider_used = ai_resp.provider

    report = SkillGapReport(
        user_id=user.id,
        career_id=career.id,
        career_title=career.title,
        known_skills=known,
        matching_skills=matching,
        missing_skills=missing,
        extra_skills=extra,
        priority_recommendations=priority_recs,
        readiness_score=score,
        ai_explanation=ai_explanation,
        ai_provider_used=ai_provider_used,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "career": report.career_title,
        "readiness_score": report.readiness_score,
        "known_skills": report.known_skills,
        "matching_skills": report.matching_skills,
        "missing_skills": report.missing_skills,
        "extra_skills": report.extra_skills,
        "priority_recommendations": report.priority_recommendations,
        "ai_explanation": report.ai_explanation,
        "ai_provider_used": report.ai_provider_used,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/reports")
def list_reports(
    response: Response,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    base = select(SkillGapReport).where(SkillGapReport.user_id == user.id)
    total = len(db.execute(base).scalars().all())
    rows = db.execute(
        base.order_by(SkillGapReport.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).scalars().all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "reports": [
            {
                "id": r.id,
                "career": r.career_title,
                "readiness_score": r.readiness_score,
                "matching_skills": r.matching_skills,
                "missing_skills": r.missing_skills,
                "extra_skills": r.extra_skills,
                "priority_recommendations": r.priority_recommendations,
                "ai_explanation": r.ai_explanation,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.delete("/reports/{report_id}")
def delete_report(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    row = db.execute(
        select(SkillGapReport).where(SkillGapReport.id == report_id, SkillGapReport.user_id == user.id)
    ).scalar_one_or_none()
    if not row:
        raise AppError(404, "report_not_found", "Skill gap report not found.")
    db.delete(row)
    db.commit()
    return {"message": "Report deleted."}
