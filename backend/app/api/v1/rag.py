"""ACL-scoped RAG endpoints for cited career guidance and private personal notes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import RagDocument, User
from app.db.session import get_db
from app.services.rag.service import answer_with_rag, ingest_document

router = APIRouter(prefix="/rag", tags=["Career Assistant (RAG)"])


class RagQueryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=3, max_length=600)
    category: str | None = Field(default=None, max_length=60)


class RagNoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=200)
    content: str = Field(min_length=20, max_length=12_000)
    category: str = Field(default="personal_notes", max_length=60)


@router.post("/ask")
def ask_assistant(
    payload: RagQueryIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return answer_with_rag(
        db,
        query=payload.query,
        user_id=user.id,
        category=payload.category,
        user_consent=user.ai_consent_given,
    )


@router.get("/documents")
def list_documents(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(
        select(RagDocument)
        .where(or_(RagDocument.is_public.is_(True), RagDocument.owner_user_id == user.id))
        .order_by(RagDocument.created_at.desc())
    ).scalars().all()
    return {
        "documents": [
            {
                "id": d.id,
                "title": d.title,
                "source": d.source,
                "category": d.category,
                "is_public": d.is_public,
                "is_mine": d.owner_user_id == user.id,
                "created_at": d.created_at.isoformat(),
            }
            for d in rows
        ]
    }


@router.post("/documents", status_code=status.HTTP_201_CREATED)
def add_personal_document(
    payload: RagNoteIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    # Students can only ingest PRIVATE documents scoped to themselves
    doc = ingest_document(
        db,
        title=payload.title,
        content=payload.content,
        source="Student Personal Note",
        category=payload.category,
        is_public=False,
        owner_user_id=user.id,
    )
    return {"id": doc.id, "title": doc.title, "is_public": False, "created_at": doc.created_at.isoformat()}


@router.delete("/documents/{doc_id}")
def delete_personal_document(
    doc_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    doc = db.execute(
        select(RagDocument).where(RagDocument.id == doc_id, RagDocument.owner_user_id == user.id)
    ).scalar_one_or_none()
    if not doc:
        raise AppError(404, "document_not_found", "Document not found or cannot be deleted.")
    db.delete(doc)
    db.commit()
    return {"message": "Document deleted."}
