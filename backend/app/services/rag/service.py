"""RAG ingestion, deterministic local embedding, ACL-scoped similarity search, and cited QA."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import RagChunk, RagDocument
from app.services.ai.prompts import RAG_QA_SYSTEM, delimit_untrusted
from app.services.ai.tracker import generate_tracked

_TOKEN_RE = re.compile(r"[a-z0-9+#.]{2,}")
_EMBED_DIM = 128


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def chunk_text(text: str, chunk_size: int = 450, overlap: int = 60) -> list[str]:
    words = clean_text(text).split()
    if not words:
        return []
    chunks: list[str] = []
    step = max(1, chunk_size - overlap)
    for start in range(0, len(words), step):
        piece = " ".join(words[start : start + chunk_size]).strip()
        if piece:
            chunks.append(piece)
        if start + chunk_size >= len(words):
            break
    return chunks


def embed_text(text: str, dim: int = _EMBED_DIM) -> list[float]:
    """Deterministic L2-normalized hashed bag-of-words embedding for zero-cost offline RAG.

    Works identically on SQLite and PostgreSQL without requiring external API keys.
    Can be swapped for OpenAI/Gemini/pgvector embeddings via the same interface.
    """
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall((text or "").lower())
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return float(dot)


def ingest_document(
    db: Session,
    *,
    title: str,
    content: str,
    source: str = "CareerForge Curated Guide",
    category: str = "career_guidance",
    is_public: bool = True,
    owner_user_id: int | None = None,
) -> RagDocument:
    cleaned = clean_text(content)
    doc = RagDocument(
        title=title.strip()[:200],
        source=source.strip()[:200],
        category=category.strip()[:60],
        is_public=is_public,
        owner_user_id=owner_user_id,
        content=cleaned,
    )
    db.add(doc)
    db.flush()
    for idx, piece in enumerate(chunk_text(cleaned)):
        db.add(
            RagChunk(
                document_id=doc.id,
                chunk_index=idx,
                text=piece,
                embedding=embed_text(piece),
                token_count=len(piece.split()),
            )
        )
    db.commit()
    db.refresh(doc)
    return doc


@dataclass
class RetrievedChunk:
    document_id: int
    title: str
    source: str
    category: str
    text: str
    score: float


def retrieve(
    db: Session,
    *,
    query: str,
    user_id: int,
    category: str | None = None,
    top_k: int = 4,
) -> list[RetrievedChunk]:
    """Mandatory ACL-scoped retrieval: only public docs OR docs owned by user_id."""
    q_vec = embed_text(query)
    q_tokens = set(_TOKEN_RE.findall((query or "").lower()))

    stmt = (
        select(RagChunk, RagDocument)
        .join(RagDocument, RagChunk.document_id == RagDocument.id)
        .where(
            or_(
                RagDocument.is_public.is_(True),
                RagDocument.owner_user_id == user_id,
            )
        )
    )
    if category:
        stmt = stmt.where(RagDocument.category == category)

    scored: list[RetrievedChunk] = []
    for chunk, doc in db.execute(stmt).all():
        sim = cosine_similarity(q_vec, chunk.embedding or [])
        c_tokens = set(_TOKEN_RE.findall(chunk.text.lower()))
        lexical = len(q_tokens & c_tokens) / max(1, len(q_tokens)) if q_tokens else 0.0
        hybrid = round(0.55 * sim + 0.45 * lexical, 4)
        if hybrid > 0.05:
            scored.append(
                RetrievedChunk(
                    document_id=doc.id,
                    title=doc.title,
                    source=doc.source,
                    category=doc.category,
                    text=chunk.text,
                    score=hybrid,
                )
            )
    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:top_k]


def answer_with_rag(
    db: Session,
    *,
    query: str,
    user_id: int,
    category: str | None = None,
    user_consent: bool = False,
) -> dict[str, object]:
    chunks = retrieve(db, query=query, user_id=user_id, category=category, top_k=4)
    if not chunks:
        return {
            "query": query,
            "answer": (
                "I could not find sufficient verified career guidance in the knowledge base "
                "to answer this question reliably. Try asking about resumes, skill gaps, "
                "roadmaps, SQL/Python/DSA preparation, or campus placement interviews."
            ),
            "citations": [],
            "provider": "rag-no-evidence",
            "grounded": False,
        }

    context_blocks = [
        f"[{i}] {c.title} ({c.source}):\n{delimit_untrusted(f'doc_{c.document_id}', c.text, 1200)}"
        for i, c in enumerate(chunks, start=1)
    ]
    prompt = (
        f"Student question: {delimit_untrusted('question', query, 600)}\n\n"
        f"<retrieved_context>\n" + "\n\n".join(context_blocks) + "\n</retrieved_context>"
    )
    ai_resp = generate_tracked(
        db,
        user_id=user_id,
        feature="rag_qa",
        system=RAG_QA_SYSTEM,
        prompt=prompt,
        max_tokens=450,
        consent_required=True,
        user_consent=user_consent,
    )
    citations = [
        {
            "index": i,
            "document_id": c.document_id,
            "title": c.title,
            "source": c.source,
            "category": c.category,
            "score": c.score,
            "excerpt": c.text[:220] + ("..." if len(c.text) > 220 else ""),
        }
        for i, c in enumerate(chunks, start=1)
    ]
    if ai_resp and not ai_resp.is_mock:
        answer_text = ai_resp.text
        provider = ai_resp.provider
    else:
        top = chunks[0]
        answer_text = (
            f"Based on verified guidance [1] ({top.title}): {top.text} "
            f"(Using local extractive RAG because no live external LLM is configured.)"
        )
        provider = "rag-extractive"

    return {
        "query": query,
        "answer": answer_text,
        "citations": citations,
        "provider": provider,
        "grounded": True,
    }
