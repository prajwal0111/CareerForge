import os
import json

from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, URL


LOCAL = os.getenv("CAREERFORGE_MODE", "local") != "postgres"

if LOCAL:
    from local_store import local_engine
    engine = local_engine()
else:
    load_dotenv(
        Path(__file__).with_name(".env"),
        override=True
    )


    # Database connection

    database_url = URL.create(

        drivername="postgresql+pg8000",

        username=os.environ["DB_USER"],

        password=os.environ["DB_PASSWORD"],

        host=os.environ["DB_HOST"],

        port=int(os.environ["DB_PORT"]),

        database=os.environ["DB_NAME"]

    )


    engine = create_engine(

        database_url,

        pool_pre_ping=True,

        hide_parameters=True

    )


# Test database connection

def test_connection():

    with engine.connect() as connection:

        result = connection.execute(text("SELECT 1"))

        print(
            "Database connected successfully:",
            result.scalar()
        )


# Save authenticated student's report

def report_sql(query):
    if LOCAL:
        for field in ("known_skills", "matching_skills", "missing_skills", "extra_skills"):
            query = query.replace(f"CAST(:{field} AS JSONB)", f":{field}")
    return text(query)


def save_student_report(student, user_id):

    report = student["report"]


    with engine.begin() as connection:

        student_id = connection.execute(

            text("""
                INSERT INTO students (
                    name,
                    college,
                    target_career
                )

                VALUES (
                    :name,
                    :college,
                    :career
                )

                RETURNING id
            """),

            {
                "name": student["name"],
                "college": student["college"],
                "career": student["career"]
            }

        ).scalar_one()


        report_id = connection.execute(

            report_sql("""
                INSERT INTO skill_reports (
                    student_id,
                    user_id,
                    known_skills,
                    matching_skills,
                    missing_skills,
                    extra_skills,
                    percentage
                )

                VALUES (
                    :student_id,
                    :user_id,
                    CAST(:known_skills AS JSONB),
                    CAST(:matching_skills AS JSONB),
                    CAST(:missing_skills AS JSONB),
                    CAST(:extra_skills AS JSONB),
                    :percentage
                )

                RETURNING id
            """),

            {

                "student_id": student_id,

                "user_id": user_id,

                "known_skills":
                    json.dumps(student["skills"]),

                "matching_skills":
                    json.dumps(report["matching"]),

                "missing_skills":
                    json.dumps(report["missing"]),

                "extra_skills":
                    json.dumps(report["extra"]),

                "percentage":
                    report["percentage"]

            }

        ).scalar_one()


    return {
        "student_id": student_id,
        "report_id": report_id
    }


# Retrieve reports belonging to the current user

def get_reports(user_id):

    with engine.connect() as connection:

        result = connection.execute(

            text("""
                SELECT
                    skill_reports.id,
                    students.target_career AS career,
                    skill_reports.percentage,
                    skill_reports.created_at

                FROM skill_reports

                INNER JOIN students
                ON students.id = skill_reports.student_id

                WHERE skill_reports.user_id = :user_id

                ORDER BY skill_reports.id DESC

                LIMIT 50
            """),

            {"user_id": user_id}

        )


        reports = []

        for row in result.mappings():

            reports.append({

                "id": row["id"],

                "career": row["career"],

                "percentage": float(row["percentage"]),

                "created_at": row["created_at"]

            })


        return reports


if __name__ == "__main__":
    test_connection()