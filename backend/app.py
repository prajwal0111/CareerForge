from fastapi import FastAPI, HTTPException, Depends

from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel

from sqlalchemy.exc import SQLAlchemyError

from careers import CAREERS

from skill_analyzer import analyze_skills

from database import save_student_report, get_reports

from auth import router as auth_router, get_current_user


app = FastAPI(title="CareerForge")


app.include_router(auth_router)

from database import LOCAL
if LOCAL:
    from preparation import router
    app.include_router(router)
else:
    @app.get("/prep")
    def unavailable():
        raise HTTPException(503, "Preparation tools require local SQLite mode.")


# CORS configuration

app.add_middleware(

    CORSMiddleware,

    allow_origins=[

        "http://127.0.0.1:5500",

        "http://localhost:5500",

        "http://localhost:5173",

        "http://127.0.0.1:5173"

    ],

    allow_methods=["GET", "POST"],

    allow_headers=["Content-Type", "Authorization"]

)


# Student request model

class Student(BaseModel):

    college: str

    career: str

    skills: list[str]


# Home API

@app.get("/")
def home():

    return {
        "message": "Welcome to CareerForge"
    }


# Career list API

@app.get("/careers")
def get_careers():

    return {
        "careers": list(CAREERS.keys())
    }


# Protected skill analysis API

@app.post("/analyze-skills")
def analyze_student(

    student: Student,

    current_user: dict = Depends(get_current_user)

):

    if student.career not in CAREERS:

        raise HTTPException(
            status_code=400,
            detail="Invalid career selection"
        )


    student_skills = {

        skill.strip().lower()

        for skill in student.skills

        if skill.strip()

    }


    if not student.college.strip():

        raise HTTPException(
            status_code=400,
            detail="College name cannot be empty"
        )


    if len(student.college.strip()) > 150:

        raise HTTPException(
            status_code=400,
            detail="College name is too long"
        )


    if not student_skills:

        raise HTTPException(
            status_code=400,
            detail="Please enter at least one skill"
        )


    required_skills = CAREERS[student.career]


    report = analyze_skills(

        student_skills,

        required_skills

    )


    student_data = {

        "name": current_user["name"],

        "college": student.college.strip(),

        "career": student.career,

        "skills": sorted(student_skills),

        "report": report

    }


    try:

        saved = save_student_report(

            student_data,

            current_user["id"]

        )


    except SQLAlchemyError:

        raise HTTPException(

            status_code=500,

            detail="Unable to save the skill report"

        )


    student_data.update(saved)


    return student_data


# Protected reports endpoint

@app.get("/reports")
def read_reports(

    current_user: dict = Depends(get_current_user)

):

    try:

        reports = get_reports(

            current_user["id"]

        )


        return {
            "reports": reports
        }


    except SQLAlchemyError:

        raise HTTPException(

            status_code=500,

            detail="Unable to retrieve reports"

        )