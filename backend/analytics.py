"""Aggregate student metrics only. Each student's latest assessment counts once."""
from collections import Counter
import json
from sqlalchemy import text
from coding import BANK
from interview import RUBRICS


def summary(db):
    students = set(db.scalars(text("SELECT id FROM users EXCEPT SELECT user_id FROM admins")))
    gaps = Counter()
    scores = []
    for row in db.execute(text("""
        SELECT user_id, percentage, missing_skills FROM skill_reports
        WHERE id IN (SELECT MAX(id) FROM skill_reports GROUP BY user_id)
    """)):
        if row.user_id in students:
            scores.append(float(row.percentage))
            gaps.update(json.loads(row.missing_skills))

    solvers, interviewed = set(), set()
    solved = 0
    saves = Counter()
    for uid, item in db.execute(text("SELECT user_id, item FROM activity")):
        if uid not in students:
            continue
        if item in BANK:
            solvers.add(uid)
            solved += 1
        elif item in RUBRICS:
            interviewed.add(uid)
        elif item.startswith("job/"):
            saves[item] += 1
    jobs = [dict(title=j.title, company=j.company, id=j.id, saves=saves[f"job/{j.id}"])
            for j in db.execute(text("SELECT id,title,company FROM jobs WHERE active=1 ORDER BY id DESC"))]
    return dict(students=len(students), assessed=len(scores),
                average=round(sum(scores)/len(scores), 1) if scores else None,
                gaps=gaps.most_common(), solvers=len(solvers), solved=solved,
                interviewed=len(interviewed), jobs=jobs)
