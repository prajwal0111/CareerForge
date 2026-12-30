"""Coding practice endpoints.

CRITICAL SECURITY INVARIANT:
Arbitrary student code is NEVER executed on the FastAPI host server.
When SANDBOX_ENABLED is false (default), submissions are verified in safe
output-tracing mode against expected outputs.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import CodingProblem, CodingSubmission, User
from app.db.session import get_db

router = APIRouter(prefix="/coding", tags=["Coding Practice"])


class SubmitCodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=8000)
    mode: str = Field(default="output_trace", pattern="^(output_trace|sandbox_run)$")
    language: str = Field(default="python", max_length=32)


@router.get("/problems")
def list_problems(
    response: Response,
    difficulty: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    settings = get_settings()
    stmt = select(CodingProblem).where(CodingProblem.is_active.is_(True))
    if difficulty:
        stmt = stmt.where(CodingProblem.difficulty == difficulty.lower())
    if topic:
        stmt = stmt.where(CodingProblem.topic == topic.lower())
    problems = db.execute(stmt.order_by(CodingProblem.id)).scalars().all()

    solved_ids = set(
        db.execute(
            select(CodingSubmission.problem_id).where(
                CodingSubmission.user_id == user.id,
                CodingSubmission.passed.is_(True),
            )
        ).scalars().all()
    )
    return {
        "sandbox_enabled": settings.sandbox_enabled,
        "execution_notice": (
            "Remote isolated code execution is active."
            if settings.sandbox_enabled
            else "Arbitrary code execution is disabled on the API host for security. Use output-tracing mode to verify your answer safely."
        ),
        "problems": [
            {
                "id": p.id,
                "slug": p.slug,
                "title": p.title,
                "difficulty": p.difficulty,
                "topic": p.topic,
                "prompt": p.prompt,
                "starter_code": p.starter_code,
                "hint": p.hint,
                "solved": p.id in solved_ids,
                "explanation": p.explanation if p.id in solved_ids else None,
            }
            for p in problems
        ],
    }


@router.post("/problems/{problem_id}/submit")
def submit_solution(
    problem_id: int,
    payload: SubmitCodeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    problem = db.execute(
        select(CodingProblem).where(CodingProblem.id == problem_id, CodingProblem.is_active.is_(True))
    ).scalar_one_or_none()
    if not problem:
        raise AppError(404, "problem_not_found", "Coding problem not found.")

    settings = get_settings()
    if payload.mode == "sandbox_run":
        if not settings.sandbox_enabled:
            raise AppError(
                503,
                "sandbox_disabled",
                "Arbitrary code execution is disabled on this server because no isolated sandbox runner is configured.",
            )
        raise AppError(
            503,
            "sandbox_unavailable",
            "External sandbox execution adapter is not connected in this deployment.",
        )

    cleaned = payload.answer.strip()
    passed = cleaned == problem.expected_output.strip()
    feedback = (
        f"Correct! {problem.explanation}"
        if passed
        else "Output does not match yet. Check the hint and trace each variable step by step."
    )

    sub = CodingSubmission(
        user_id=user.id,
        problem_id=problem.id,
        language=payload.language,
        mode="output_trace",
        submitted_answer=cleaned,
        passed=passed,
        status="accepted" if passed else "wrong_answer",
        runtime_ms=0.0,
        memory_kb=0,
        feedback=feedback,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)

    return {
        "submission_id": sub.id,
        "problem_id": problem.id,
        "passed": sub.passed,
        "status": sub.status,
        "feedback": sub.feedback,
        "explanation": problem.explanation if passed else None,
        "created_at": sub.created_at.isoformat(),
    }


@router.get("/submissions")
def list_submissions(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(
        select(CodingSubmission, CodingProblem.title)
        .join(CodingProblem, CodingProblem.id == CodingSubmission.problem_id)
        .where(CodingSubmission.user_id == user.id)
        .order_by(CodingSubmission.created_at.desc())
        .limit(50)
    ).all()
    return {
        "submissions": [
            {
                "id": sub.id,
                "problem_id": sub.problem_id,
                "problem_title": title,
                "passed": sub.passed,
                "status": sub.status,
                "mode": sub.mode,
                "created_at": sub.created_at.isoformat(),
            }
            for sub, title in rows
        ]
    }
