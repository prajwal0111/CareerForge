"""Mock interview endpoints (text-first) with transparent rubric and history."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import InterviewAnswer, InterviewSession, User
from app.db.session import get_db
from app.services.ai.prompts import INTERVIEW_EVAL_SYSTEM, delimit_untrusted
from app.services.ai.tracker import generate_tracked
from app.services.interview_service import evaluate_answer_deterministic, pick_questions

router = APIRouter(prefix="/interviews", tags=["Mock Interviews"])


class StartInterviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interview_type: str = Field(pattern="^(hr|technical|behavioral|role_specific)$")
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    target_role: str = Field(default="Software Developer", max_length=120)


class SubmitAnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer_text: str = Field(min_length=5, max_length=4000)
    use_ai: bool = False


def _serialize_session(s: InterviewSession) -> dict[str, object]:
    return {
        "id": s.id,
        "interview_type": s.interview_type,
        "difficulty": s.difficulty,
        "target_role": s.target_role,
        "status": s.status,
        "overall_score": s.overall_score,
        "created_at": s.created_at.isoformat(),
        "answers": [
            {
                "id": a.id,
                "order_index": a.order_index,
                "question": a.question,
                "follow_up_question": a.follow_up_question,
                "answer_text": a.answer_text,
                "score": a.score,
                "criteria_breakdown": a.criteria_breakdown,
                "communication_feedback": a.communication_feedback,
                "model_answer": a.model_answer if a.submitted_at else None,
                "improvement_tips": a.improvement_tips,
                "ai_provider_used": a.ai_provider_used,
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            }
            for a in s.answers
        ],
    }


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def start_session(
    payload: StartInterviewIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    questions = pick_questions(payload.interview_type, payload.difficulty)
    session_obj = InterviewSession(
        user_id=user.id,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        target_role=payload.target_role,
        status="in_progress",
    )
    db.add(session_obj)
    db.flush()
    for idx, q in enumerate(questions):
        db.add(
            InterviewAnswer(
                session_id=session_obj.id,
                order_index=idx,
                question=q["question"],
                follow_up_question=q["follow_up"],
                model_answer=q["model_answer"],
            )
        )
    db.commit()
    db.refresh(session_obj)
    return _serialize_session(session_obj)


@router.get("/sessions")
def list_sessions(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(
        select(InterviewSession)
        .where(InterviewSession.user_id == user.id)
        .order_by(InterviewSession.created_at.desc())
        .limit(50)
    ).scalars().all()
    return {"sessions": [_serialize_session(r) for r in rows]}


@router.post("/sessions/{session_id}/answers/{answer_id}")
def submit_answer(
    session_id: int,
    answer_id: int,
    payload: SubmitAnswerIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    session_obj = db.execute(
        select(InterviewSession).where(InterviewSession.id == session_id, InterviewSession.user_id == user.id)
    ).scalar_one_or_none()
    if not session_obj:
        raise AppError(404, "session_not_found", "Interview session not found.")

    ans = db.execute(
        select(InterviewAnswer).where(InterviewAnswer.id == answer_id, InterviewAnswer.session_id == session_obj.id)
    ).scalar_one_or_none()
    if not ans:
        raise AppError(404, "question_not_found", "Interview question not found.")

    evaluation = evaluate_answer_deterministic(payload.answer_text)
    feedback_text = str(evaluation["communication_feedback"])
    provider_used = "deterministic"

    if payload.use_ai:
        prompt = (
            f"Question: {ans.question}\n"
            f"Candidate role: {session_obj.target_role} ({session_obj.difficulty})\n"
            f"{delimit_untrusted('answer', payload.answer_text, 2500)}"
        )
        ai_resp = generate_tracked(
            db,
            user_id=user.id,
            feature="interview_eval",
            system=INTERVIEW_EVAL_SYSTEM,
            prompt=prompt,
            max_tokens=350,
            consent_required=True,
            user_consent=user.ai_consent_given,
        )
        if ai_resp:
            feedback_text = f"{feedback_text}\n\n{ai_resp.text}"
            provider_used = ai_resp.provider

    ans.answer_text = payload.answer_text.strip()
    ans.score = float(evaluation["score"])  # type: ignore[arg-type]
    ans.criteria_breakdown = evaluation["criteria"]  # type: ignore[arg-type]
    ans.communication_feedback = feedback_text
    ans.improvement_tips = evaluation["improvement_tips"]  # type: ignore[arg-type]
    ans.ai_provider_used = provider_used
    ans.submitted_at = datetime.now(timezone.utc)

    # Recompute session overall score
    answered = [a.score for a in session_obj.answers if a.score is not None]
    session_obj.overall_score = round(sum(answered) / len(answered), 1) if answered else None
    if all(a.submitted_at is not None for a in session_obj.answers):
        session_obj.status = "completed"

    db.commit()
    db.refresh(session_obj)
    return _serialize_session(session_obj)
