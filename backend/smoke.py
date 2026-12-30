"""Run as a standalone process with synthetic accounts, no network or disk database."""
import asyncio
import json
import os

if __name__ != "__main__":
    raise ImportError("Run smoke.py directly")

os.environ["CAREERFORGE_MODE"] = "test"
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1] / "tests"))
from sample_docx import sample
from app import app
from preparation import DOCX_TYPE
from database import engine
assert engine.url.database == ":memory:"


async def call(path, token="", body=None, status=200):
    events = []
    raw = isinstance(body, bytes)
    async def receive():
        return {"type": "http.request", "body": body if raw else json.dumps(body).encode()}
    async def send(event):
        events.append(event)
    await app({"type":"http", "method":"GET" if body is None else "POST",
               "path":path, "query_string":b"", "scheme":"http",
               "headers":[(b"content-type", DOCX_TYPE.encode() if raw else b"application/json"),
                          (b"authorization", ("Bearer "+token).encode())]},
              receive, send)
    assert events[0]["status"] == status, (path, events[0]["status"], status)
    return json.loads(events[1]["body"])


async def account(name):
    body = dict(name=name, email=name+"@example.com", password="Synthetic test pass 546!")
    await call("/auth/register", body={**body,"role":"admin"}, status=201)
    result = await call("/auth/login", body=body)
    return result["access_token"]


async def run():
    await call("/prep", status=401)
    student = await account("learner")
    admin = await account("manager")
    assert (await call("/auth/me", student))["role"] == "student"
    with engine.begin() as db:
        db.exec_driver_sql("INSERT INTO admins SELECT id FROM users WHERE name='manager'")
    assert (await call("/auth/me", admin))["role"] == "admin"
    await call("/prep/analytics", status=401)
    await call("/prep/analytics", student, status=403)
    initial = await call("/prep/analytics", admin)
    assert initial["students"] == 1 and initial["average"] is None
    doc = "/prep/resume-docx"
    await call(doc, "", sample(), 401)
    assert (await call(doc, student, sample()))["text"] == "Python\nGit projects"
    for bad in (b"%PDF", b"PK\x03\x04broken", sample("<broken>"),
                sample("<!DOCTYPE foo><foo/>"), sample("a"*1048577)):
        await call(doc, student, bad, 400)
    await call(doc, student, b"x"*2097153, 413)
    await call(doc, student, {}, 415)
    job = dict(title="Intern", company="Example", career="AI Engineer")
    await call("/prep/jobs", student, job, 403)
    await call("/prep/jobs", admin, job)
    result = await call("/analyze-skills", student, dict(college="Test College",
                        career=job["career"], skills=["Python","python","GIT"]))
    assert result["report"]["percentage"] == 40
    assert (await call("/reports", student))["reports"][0]["percentage"] == 40
    state = await call("/prep", student)
    assert state["missing"] == ["deep learning","fastapi","ml"]
    assert state["jobs"][0]["title"] == "Intern"
    await call("/prep/complete", student, {"item":"code1","answer":"0"}, 400)
    await call("/prep/complete", student, {"item":"hr","answer":"short"}, 400)
    for item, answer in [("AI Engineer/ml",""),("job/1",""),("code1","6"),("code1","6"),
                         ("hr","Our team disagreed on scope so I ran a trial and we chose the faster method.")]:
        await call("/prep/complete", student, dict(item=item,answer=answer))
    assert len((await call("/prep", student))["done"]) == 4
    answer = "I reproduced the bug caused by a missing value and replaced the parser with a stricter one."
    result = await call("/prep/complete", student, dict(item="technical", answer=answer))
    assert result["feedback"]["detected"] == ["Reproduction", "Cause", "Fix"]
    assert "regression test" in result["feedback"]["suggestions"][0]
    revised = answer + " I verified the fix."
    result = await call("/prep/complete", student, dict(item="technical", answer=revised))
    assert len(result["feedback"]["detected"]) == 4
    assert revised not in json.dumps(result)
    result = await call("/prep/complete", student, dict(item="hr", answer=answer))
    assert not result["feedback"]["detected"]
    assert len(result["feedback"]["suggestions"]) == 4
    assert len((await call("/prep", student))["done"]) == 5
    assert not (await call("/prep", admin))["done"]
    assert not (await call("/reports", admin))["reports"]
    stats = await call("/prep/analytics", admin)
    assert stats["assessed"] == stats["solvers"] == stats["interviewed"] == 1
    assert stats["solved"] == stats["jobs"][0]["saves"] == 1
    assert stats["average"] == 40 and "example.com" not in json.dumps(stats)
    await call("/analyze-skills", student, dict(college="Test", career=job["career"], skills=["python"]))
    stats = await call("/prep/analytics", admin)
    assert stats["average"] == 20 and dict(stats["gaps"])["git"] == 1
    await call("/prep/jobs/1/close", student, {}, 403)
    await call("/prep/jobs/1/close", admin, {})
    assert not (await call("/prep", student))["jobs"]
    bank = (await call("/prep", admin))["coding"]
    answers = ["6","3","ln","15","5","5","ac","2","15","2","3","10","9","12","4"]
    assert len(bank) == len(answers)
    assert {q["level"] for q in bank} == {"Easy","Medium","Hard"}
    for q, expected in zip(bank, answers):
        assert q["hint"] and "answer" not in q and "explanation" not in q
        await call("/prep/complete", admin, dict(item=q["id"],answer="print(6)"), 400)
        await call("/prep/complete", admin, dict(item=q["id"],answer=expected))
    assert all(q["explanation"] for q in (await call("/prep", admin))["coding"])
    assert sum("explanation" in q for q in (await call("/prep", student))["coding"]) == 1
    await call("/prep/complete", student, dict(item="code999"), 400)
    final = await call("/prep/analytics", admin)
    assert final["solved"] == 1 and not final["jobs"]
    print("CareerForge API smoke checks passed")


asyncio.run(run())
