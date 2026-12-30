import os
from pathlib import Path
from sqlalchemy import create_engine, URL
from sqlalchemy.pool import StaticPool


def local_engine():
    memory = os.getenv("CAREERFORGE_MODE") == "test"
    path = ":memory:" if memory else str(Path(__file__).with_name("careerforge.sqlite3"))
    engine = create_engine(URL.create("sqlite", database=path),
                           connect_args={"check_same_thread": False},
                           hide_parameters=True, **({"poolclass": StaticPool} if memory else {}))
    with engine.begin() as db:
        for schema in [
            "users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password_hash TEXT)",
            "students(id INTEGER PRIMARY KEY, name TEXT, college TEXT, target_career TEXT)",
            """skill_reports(id INTEGER PRIMARY KEY, student_id INTEGER, user_id INTEGER,
               known_skills TEXT, matching_skills TEXT, missing_skills TEXT, extra_skills TEXT,
               percentage REAL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""",
            "admins(user_id INTEGER PRIMARY KEY)",
            "jobs(id INTEGER PRIMARY KEY, title TEXT, company TEXT, career TEXT, active INTEGER DEFAULT 1)",
            "activity(user_id INTEGER, item TEXT, PRIMARY KEY(user_id,item))"
        ]:
            db.exec_driver_sql("CREATE TABLE IF NOT EXISTS " + schema)
    return engine


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Grant local job management to a registered account")
    parser.add_argument("email")
    with local_engine().begin() as db:
        result = db.exec_driver_sql("INSERT OR IGNORE INTO admins SELECT id FROM users WHERE email=?",
                                    (parser.parse_args().email.lower(),))
        if not result.rowcount:
            parser.error("Unknown account or already an admin")
