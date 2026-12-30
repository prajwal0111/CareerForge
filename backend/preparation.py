import json
from coding import BANK, questions
from interview import review, RUBRICS
from resume_docx import extract_docx, MAX_BYTES
from fastapi import Request, APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from auth import get_current_user
from careers import CAREERS
from database import engine

DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
router = APIRouter(prefix="/prep")


def latest(db, uid):
    return db.execute(text("""
        SELECT target_career, missing_skills FROM skill_reports r
        JOIN students s ON r.student_id=s.id WHERE user_id=:uid
        ORDER BY r.id DESC LIMIT 1
    """), {"uid": uid}).first()


@router.get("")
def workspace(user=Depends(get_current_user)):
    with engine.connect() as db:
        row = latest(db, user["id"])
        jobs = db.execute(text("SELECT id,title,company,career FROM jobs WHERE active=1 ORDER BY id DESC"))
        done = db.scalars(text("SELECT item FROM activity WHERE user_id=:id"),
                          {"id": user["id"]}).all()
        return dict(careers={k: sorted(v) for k,v in CAREERS.items()},
                    career=row[0] if row else None,
                    missing=json.loads(row[1]) if row else [],
                    jobs=[dict(j) for j in jobs.mappings()],
                    done=done, coding=list(questions(set(done))))


def admin(user=Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin access required")


class Job(BaseModel):
    title: str = Field(max_length=100)
    company: str = Field(max_length=100)
    career: str


@router.post("/jobs", dependencies=[Depends(admin)])
def post_job(job: Job):
    if not job.title.strip() or not job.company.strip() or job.career not in CAREERS:
        raise HTTPException(400, "Enter a title, company and valid career")
    with engine.begin() as db:
        db.execute(text("INSERT INTO jobs(title,company,career) VALUES (:title,:company,:career)"),
                   dict(title=job.title.strip(), company=job.company.strip(), career=job.career))
    return {"posted": True}


@router.post("/jobs/{job_id}/close", dependencies=[Depends(admin)])
def close(job_id: int):
    with engine.begin() as db:
        if not db.execute(text("UPDATE jobs SET active=0 WHERE id=:id AND active=1"),
                          {"id": job_id}).rowcount:
            raise HTTPException(404, "Job no longer open")
    return {"closed": True}


class Completion(BaseModel):
    item: str = Field(max_length=120)
    answer: str = Field(default="", max_length=3000)


@router.post("/complete")
def complete(data: Completion, user=Depends(get_current_user)):
    item = data.item
    with engine.begin() as db:
        row = latest(db, user["id"])
        steps = {f"{row[0]}/{skill}" for skill in json.loads(row[1])} if row else set()
        if item in BANK:
            if data.answer.strip() != BANK[item]["answer"]:
                raise HTTPException(400, "Try again. Trace each step or open the hint.")
        elif item in RUBRICS:
            if len(data.answer.split()) < 15:
                raise HTTPException(400, "Give a specific example in at least 15 words.")
        elif item.startswith("job/"):
            if not db.scalar(text("SELECT 1 FROM jobs WHERE active=1 AND CAST(id AS TEXT)=:id"),
                             {"id": item[4:]}):
                raise HTTPException(404, "Job no longer open")
        elif item not in steps:
            raise HTTPException(400, "Unknown task or outdated roadmap")
        db.execute(text("INSERT OR IGNORE INTO activity(user_id,item) VALUES (:uid,:item)"),
                   {"uid": user["id"], "item": item})
    return {"completed": item, "feedback": review(item, data.answer) if item in RUBRICS else None}


@router.get("/analytics", dependencies=[Depends(admin)])
def analytics():
    from analytics import summary
    with engine.connect() as db:
        return summary(db)


@router.post("/resume-docx")
async def resume_docx(request: Request, user=Depends(get_current_user)):
    if request.headers.get("content-type") != DOCX_TYPE:
        raise HTTPException(415, "Choose a DOCX file.")
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Choose a DOCX file up to 2 MiB.")
        content.extend(chunk)
    try:
        return {"text": extract_docx(content)}
    except ValueError:
        raise HTTPException(400, "Cannot read this DOCX. Paste plain text instead.") from None
