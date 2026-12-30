"""End-to-end API integration tests across CareerForge Modules A–I."""

from __future__ import annotations

import io
import zipfile

import pyotp

from tests.conftest import create_admin, create_user


def _build_valid_docx(text: str) -> bytes:
    buf = io.BytesIO()
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


def test_health_and_security_headers(client):
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "X-Correlation-ID" in r.headers


def test_auth_lifecycle_mfa_and_reset(client):
    # Weak password rejected
    bad = client.post("/api/v1/auth/register", json={"name": "Weak", "email": "w@example.com", "password": "short"})
    assert bad.status_code == 400

    # Register returns 202 anti-enumeration even on duplicate
    r1 = client.post("/api/v1/auth/register", json={"name": "Alice", "email": "alice@example.com", "password": "StrongPass!2026"})
    assert r1.status_code == 202
    r2 = client.post("/api/v1/auth/register", json={"name": "Alice2", "email": "alice@example.com", "password": "StrongPass!2026"})
    assert r2.status_code == 202
    assert r2.json()["message"] == r1.json()["message"]

    # Login
    login = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "StrongPass!2026"})
    assert login.status_code == 200
    assert login.headers["Cache-Control"] == "no-store"
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # MFA setup & verify
    setup = client.post("/api/v1/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    totp = pyotp.TOTP(secret).now()
    ver = client.post("/api/v1/auth/mfa/verify", headers=headers, json={"code": totp})
    assert ver.status_code == 200

    # Login now requires TOTP
    no_mfa = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "StrongPass!2026"})
    assert no_mfa.status_code == 401
    with_mfa = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass!2026", "totp_code": pyotp.TOTP(secret).now()},
    )
    assert with_mfa.status_code == 200

    # Forgot + Reset password revokes existing sessions
    forgot = client.post("/api/v1/auth/forgot-password", json={"email": "alice@example.com"})
    assert forgot.status_code == 200
    reset_tok = forgot.json()["dev_reset_token"]
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_tok, "new_password": "NewStrongPass!2026"},
    )
    assert reset.status_code == 200

    # Old session is now revoked
    old_me = client.get("/api/v1/auth/me", headers=headers)
    assert old_me.status_code == 401


def test_refresh_rotation_and_reuse_detection(client):
    alice = create_user(client, "Alice", "rot@example.com")
    # Save original refresh cookie
    old_refresh = client.cookies.get("cf_refresh")
    assert old_refresh

    # Rotate once
    r1 = client.post("/api/v1/auth/refresh")
    assert r1.status_code == 200
    new_refresh = client.cookies.get("cf_refresh")
    assert new_refresh != old_refresh

    # Replay old revoked refresh token -> reuse detected, entire family revoked
    client.cookies.set("cf_refresh", old_refresh, path="/api/v1/auth")
    reused = client.post("/api/v1/auth/refresh")
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "token_reuse_detected"

    # Even the previously valid rotated token is now revoked
    client.cookies.set("cf_refresh", new_refresh, path="/api/v1/auth")
    after = client.post("/api/v1/auth/refresh")
    assert after.status_code == 401
    assert alice["user"]["email"] == "rot@example.com"


def test_resume_upload_analysis_and_malicious_docx_rejection(client):
    user = create_user(client, "Res User", "res@example.com")
    docx_bytes = _build_valid_docx("Education B.Tech CSE Skills Python SQL Git FastAPI Projects Built 3 REST APIs with 95% test coverage")
    up = client.post(
        "/api/v1/resumes/upload",
        headers=user["headers"],
        files={"file": ("resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        data={"target_career": "Backend Engineer"},
    )
    assert up.status_code == 201, up.text
    rid = up.json()["resume"]["id"]
    assert "python" in up.json()["resume"]["extracted_skills"]
    assert "estimate" in up.json()["quick_analysis"]["disclaimer"].lower()

    # Download authorized
    dl = client.get(f"/api/v1/resumes/{rid}/download", headers=user["headers"])
    assert dl.status_code == 200

    # Analyze with JD + mock AI
    an = client.post(
        "/api/v1/resumes/analyze",
        headers=user["headers"],
        json={
            "resume_text": "Skills: Python, SQL, Git, FastAPI. Projects: Built API handling 200 requests per second.",
            "target_career": "Backend Engineer",
            "job_description": "Looking for Python, SQL, Docker, and Git.",
            "resume_id": rid,
            "use_ai": True,
        },
    )
    assert an.status_code == 201
    assert an.json()["ai_provider_used"] == "mock"
    assert "docker" in an.json()["missing_skills"]

    # Reject bad magic signature (fake PDF)
    fake_pdf = client.post(
        "/api/v1/resumes/upload",
        headers=user["headers"],
        files={"file": ("evil.pdf", b"NOT_A_PDF", "application/pdf")},
    )
    assert fake_pdf.status_code == 400

    # Reject DOCX with DTD / XXE attempt
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", '<!DOCTYPE foo [<!ENTITY xxe "bad">]><w:document><w:body/></w:document>')
    xxe = client.post(
        "/api/v1/resumes/upload",
        headers=user["headers"],
        files={"file": ("xxe.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert xxe.status_code == 400


def test_modules_c_d_e_f_g_h_i_end_to_end(client, db_session):
    student = create_user(client, "Student", "student@example.com")
    admin = create_admin(db_session, client)

    # C. Skill Gap with alias ("ml" -> "machine learning")
    careers = client.get("/api/v1/skills/careers")
    assert careers.status_code == 200
    assert len(careers.json()["careers"]) >= 5
    sg = client.post(
        "/api/v1/skills/analyze",
        headers=student["headers"],
        json={"career": "Data Scientist", "skills": ["Python", "ml", "Git"], "use_ai": True},
    )
    assert sg.status_code == 201
    assert "machine learning" in sg.json()["matching_skills"]
    assert sg.json()["readiness_score"] > 0

    # D. Learning Roadmap + Milestone toggle
    rm = client.post(
        "/api/v1/roadmaps/generate",
        headers=student["headers"],
        json={"target_career": "Data Scientist", "weekly_hours": 10, "timeline_weeks": 8},
    )
    assert rm.status_code == 201
    rm_id = rm.json()["id"]
    m_id = rm.json()["milestones"][0]["id"]
    toggled = client.patch(f"/api/v1/roadmaps/{rm_id}/milestones/{m_id}?completed=true", headers=student["headers"])
    assert toggled.status_code == 200
    assert toggled.json()["progress_percent"] > 0

    # E. Mock Interview
    iv = client.post(
        "/api/v1/interviews/sessions",
        headers=student["headers"],
        json={"interview_type": "technical", "difficulty": "medium", "target_role": "Backend Engineer"},
    )
    assert iv.status_code == 201
    sid = iv.json()["id"]
    aid = iv.json()["answers"][0]["id"]
    ans = client.post(
        f"/api/v1/interviews/sessions/{sid}/answers/{aid}",
        headers=student["headers"],
        json={
            "answer_text": "First, I hash passwords with Argon2id and store sessions in HttpOnly cookies. Then I enforce server-side ownership checks on every API query so users cannot access another user's records.",
            "use_ai": True,
        },
    )
    assert ans.status_code == 200
    assert ans.json()["overall_score"] > 50

    # F. Coding Practice: safe trace works, sandbox_run disabled (503)
    probs = client.get("/api/v1/coding/problems", headers=student["headers"])
    assert probs.status_code == 200
    assert probs.json()["sandbox_enabled"] is False
    pid = probs.json()["problems"][0]["id"]
    blocked = client.post(
        f"/api/v1/coding/problems/{pid}/submit",
        headers=student["headers"],
        json={"answer": "print(1)", "mode": "sandbox_run"},
    )
    assert blocked.status_code == 503
    trace = client.post(
        f"/api/v1/coding/problems/{pid}/submit",
        headers=student["headers"],
        json={"answer": "14", "mode": "output_trace"},
    )
    assert trace.status_code == 200
    assert trace.json()["passed"] is True

    # G. Jobs: match explanation, demo label, bookmark, application
    jobs = client.get("/api/v1/jobs", headers=student["headers"])
    assert jobs.status_code == 200
    assert jobs.json()["jobs"][0]["is_demo"] is True
    jid = jobs.json()["jobs"][0]["id"]
    bm = client.post(f"/api/v1/jobs/{jid}/bookmark", headers=student["headers"])
    assert bm.status_code == 200 and bm.json()["saved"] is True
    app_res = client.put(f"/api/v1/jobs/{jid}/application", headers=student["headers"], json={"status": "applied", "notes": "Submitted"})
    assert app_res.status_code == 200 and app_res.json()["status"] == "applied"

    # H. Dashboard overview uses real metrics
    ov = client.get("/api/v1/dashboard/overview", headers=student["headers"])
    assert ov.status_code == 200
    assert ov.json()["summary"]["coding_solved_count"] == 1
    assert ov.json()["summary"]["skill_reports_count"] == 1

    # I. Admin dashboard protected by RBAC
    denied = client.get("/api/v1/admin/overview", headers=student["headers"])
    assert denied.status_code == 403
    allowed = client.get("/api/v1/admin/overview", headers=admin["headers"])
    assert allowed.status_code == 200
    assert allowed.json()["metrics"]["users"] >= 2
    logs = client.get("/api/v1/admin/audit-logs", headers=admin["headers"])
    assert logs.status_code == 200
    assert len(logs.json()["logs"]) > 0
