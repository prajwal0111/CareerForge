"""Resume upload (PDF/DOCX), private storage, JD analysis, history, download, and deletion."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from fastapi.responses import Response as RawResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import Career, CareerSkill, Resume, ResumeAnalysis, Skill, User
from app.db.session import get_db
from app.services.ai.prompts import RESUME_REVIEW_SYSTEM, delimit_untrusted
from app.services.ai.tracker import generate_tracked
from app.services.resume_service import (
    analyze_resume_deterministic,
    detect_sections,
    extract_docx_text,
    extract_pdf_text,
    extract_skills_from_text,
    validate_upload_magic,
)
from app.services.storage_service import delete_private_file, read_private_bytes, save_private_bytes

router = APIRouter(prefix="/resumes", tags=["Resume Analyzer"])


class TextAnalyzeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resume_text: str = Field(min_length=20, max_length=40_000)
    target_career: str = Field(default="Software Developer", max_length=120)
    job_description: str = Field(default="", max_length=12_000)
    resume_id: int | None = None
    use_ai: bool = False


def _career_skills(db: Session, career_title: str) -> list[str]:
    career = db.execute(select(Career).where(Career.title == career_title)).scalar_one_or_none()
    if not career:
        return []
    rows = db.execute(
        select(Skill.name)
        .join(CareerSkill, CareerSkill.skill_id == Skill.id)
        .where(CareerSkill.career_id == career.id)
    ).scalars().all()
    return list(rows)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    target_career: str = Form(default="Software Developer"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    settings = get_settings()
    data = await file.read(settings.max_upload_bytes + 1)
    ext, mime = validate_upload_magic(file.filename or "resume", file.content_type or "", data, settings.max_upload_bytes)

    if ext == ".docx":
        extracted = await run_in_threadpool(extract_docx_text, data)
    else:
        extracted = await run_in_threadpool(extract_pdf_text, data)

    if len(extracted.strip()) < 10:
        raise AppError(400, "empty_resume_text", "Could not extract readable text from this resume file.")

    storage_key, sha256 = save_private_bytes(data, ext)
    sections = detect_sections(extracted)
    skills = extract_skills_from_text(extracted)

    resume = Resume(
        user_id=user.id,
        original_filename=(file.filename or f"resume{ext}")[:255],
        storage_key=storage_key,
        mime_type=mime,
        size_bytes=len(data),
        sha256=sha256,
        extracted_text=extracted[:40_000],
        detected_sections=sections,
        extracted_skills=skills,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    target_skills = _career_skills(db, target_career)
    result = analyze_resume_deterministic(text=extracted, target_skills=target_skills)
    return {
        "resume": {
            "id": resume.id,
            "filename": resume.original_filename,
            "mime_type": resume.mime_type,
            "size_bytes": resume.size_bytes,
            "detected_sections": sections,
            "extracted_skills": skills,
            "extracted_text": resume.extracted_text,
            "created_at": resume.created_at.isoformat(),
        },
        "quick_analysis": result,
    }


@router.post("/analyze", status_code=status.HTTP_201_CREATED)
def analyze_resume(
    payload: TextAnalyzeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if payload.resume_id is not None:
        owned = db.execute(
            select(Resume).where(Resume.id == payload.resume_id, Resume.user_id == user.id)
        ).scalar_one_or_none()
        if not owned:
            raise AppError(404, "resume_not_found", "Referenced resume was not found.")

    target_skills = _career_skills(db, payload.target_career)
    res = analyze_resume_deterministic(
        text=payload.resume_text,
        target_skills=target_skills,
        job_description=payload.job_description,
    )

    ai_summary: str | None = None
    ai_provider_used = "deterministic"
    if payload.use_ai:
        prompt = (
            f"Target career: {payload.target_career}\n"
            f"Deterministic ATS estimate: {res['ats_score_estimate']}/100\n"
            f"Missing skills: {', '.join(res['missing_skills'])}\n"  # type: ignore[arg-type]
            f"{delimit_untrusted('resume', payload.resume_text, 4000)}\n"
            f"{delimit_untrusted('job_description', payload.job_description, 2000)}"
        )
        ai_resp = generate_tracked(
            db,
            user_id=user.id,
            feature="resume_review",
            system=RESUME_REVIEW_SYSTEM,
            prompt=prompt,
            max_tokens=500,
            consent_required=True,
            user_consent=user.ai_consent_given,
        )
        if ai_resp:
            ai_summary = ai_resp.text
            ai_provider_used = ai_resp.provider

    analysis = ResumeAnalysis(
        user_id=user.id,
        resume_id=payload.resume_id,
        target_career=payload.target_career,
        job_description=payload.job_description[:12_000],
        ats_score_estimate=float(res["ats_score_estimate"]),  # type: ignore[arg-type]
        matched_keywords=res["matched_keywords"],  # type: ignore[arg-type]
        missing_skills=res["missing_skills"],  # type: ignore[arg-type]
        suggestions=res["suggestions"],  # type: ignore[arg-type]
        formatting_feedback=res["formatting_feedback"],  # type: ignore[arg-type]
        ai_summary=ai_summary,
        ai_provider_used=ai_provider_used,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    return {
        "analysis_id": analysis.id,
        "target_career": analysis.target_career,
        "ats_score_estimate": analysis.ats_score_estimate,
        "detected_sections": res["detected_sections"],
        "extracted_skills": res["extracted_skills"],
        "matched_keywords": analysis.matched_keywords,
        "missing_skills": analysis.missing_skills,
        "suggestions": analysis.suggestions,
        "formatting_feedback": analysis.formatting_feedback,
        "ai_summary": analysis.ai_summary,
        "ai_provider_used": analysis.ai_provider_used,
        "disclaimer": analysis.disclaimer,
        "created_at": analysis.created_at.isoformat(),
    }


@router.get("")
def list_resumes(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    resumes = db.execute(
        select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc()).limit(50)
    ).scalars().all()
    analyses = db.execute(
        select(ResumeAnalysis).where(ResumeAnalysis.user_id == user.id).order_by(ResumeAnalysis.created_at.desc()).limit(50)
    ).scalars().all()
    return {
        "resumes": [
            {
                "id": r.id,
                "filename": r.original_filename,
                "size_bytes": r.size_bytes,
                "detected_sections": r.detected_sections,
                "extracted_skills": r.extracted_skills,
                "created_at": r.created_at.isoformat(),
            }
            for r in resumes
        ],
        "analyses": [
            {
                "id": a.id,
                "resume_id": a.resume_id,
                "target_career": a.target_career,
                "ats_score_estimate": a.ats_score_estimate,
                "matched_keywords": a.matched_keywords,
                "missing_skills": a.missing_skills,
                "suggestions": a.suggestions,
                "formatting_feedback": a.formatting_feedback,
                "ai_summary": a.ai_summary,
                "ai_provider_used": a.ai_provider_used,
                "disclaimer": a.disclaimer,
                "created_at": a.created_at.isoformat(),
            }
            for a in analyses
        ],
    }


@router.get("/{resume_id}/download")
def download_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> RawResponse:
    resume = db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
    ).scalar_one_or_none()
    if not resume:
        raise AppError(404, "resume_not_found", "Resume not found.")
    data = read_private_bytes(resume.storage_key)
    safe_name = resume.original_filename.replace('"', "").replace("\n", "")
    return RawResponse(
        content=data,
        media_type=resume.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.delete("/{resume_id}")
def delete_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    resume = db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
    ).scalar_one_or_none()
    if not resume:
        raise AppError(404, "resume_not_found", "Resume not found.")
    delete_private_file(resume.storage_key)
    db.delete(resume)
    db.commit()
    return {"message": "Resume deleted successfully."}
