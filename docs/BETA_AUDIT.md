# CareerForge Beta Audit

**Date:** 2026-12-30  
**Scope:** Baseline snapshot from `CareerForge-source.zip` (Git checkpoint `d48e4b6`)  
**Auditors:** Four parallel read-only specialist agents (Backend & DB, Security & Auth, AI & Features, Frontend & QA).

---

## Executive Summary

CareerForge beta has a clean, small foundation (66 files): a FastAPI backend (`backend/`) with parameterized SQL queries, hardened in-memory `.docx` extraction, `scrypt` password hashing, and static Python output-tracing exercises; plus a React 19 + Vite 8 frontend (`react-frontend/`) holding auth tokens only in memory (no `localStorage`).

However, **none of the AI capabilities are wired**, **PostgreSQL mode is incomplete** (no DDL/migrations, `/prep/*` disabled with HTTP `503`, `role` hardcoded to `"student"`), **requirements.txt is UTF-16LE and missing core packages** (`sqlalchemy`, `PyJWT`, `python-dotenv`, `email-validator`, `pg8000`), and **authentication lacks sessions, revocation, refresh tokens, logout, email verification, password reset, MFA, and rate limiting**.

---

## Repository Inventory

| Area | Status | Notes |
|---|---|---|
| `backend/app.py`, `auth.py`, `database.py`, `local_store.py`, `preparation.py`, `analytics.py` | Active | FastAPI app; `/prep/*` and admin role lookup only work in SQLite mode |
| `backend/coding.py`, `interview.py`, `resume_docx.py`, `careers.py`, `skill_analyzer.py`, `security.py`, `tokens.py` | Active | Deterministic rule-based modules |
| `backend/ai_service.py` | Orphaned | OpenAI Responses API client; never imported anywhere |
| `backend/smoke.py` | Active | Standalone ASGI smoke script (not pytest) |
| `react-frontend/` | Active | React 19 + Vite 8 + React Router; no UI/query/test libraries |
| `frontend/` | Obsolete | Legacy vanilla HTML/CSS/JS broken against auth (`POST /analyze-skills` sends no token) |
| `main.py`, `careers.py`, `skill_analyzer.py`, `storage.py`, `utils.py` | Legacy | Original CLI app + duplicate modules |
| `package.json` / `package-lock.json` (root) | Redundant | Stray `react-router` dependency |
| `run_careerforge.py`, `Start-CareerForge.cmd` | Windows-only | Crashes on Linux (`SO_EXCLUSIVEADDRUSE`, `node.exe`, `os.startfile`) |
| `requirements.txt` | Broken | UTF-16LE encoded; missing `sqlalchemy`, `PyJWT`, `python-dotenv`, `email-validator`, `pg8000` |
| `tests/browser.mjs`, `react-frontend/lessons.test.mjs` | Broken on Linux | Hardcode Windows venv/browser paths |

---

## Module A–I Reality Check

| Module | Beta Status | Real vs Deterministic vs Placeholder |
|---|---|---|
| **A. User Management** | Partial | Register/login/`/auth/me` work. Missing: logout/revocation, refresh rotation, email verification, password reset, profile edit, data export, deletion, MFA, session management. |
| **B. AI Resume Analyzer** | Partial | In-memory DOCX body extraction + client keyword check. Missing: PDF upload, secure persistent storage, section/skill extraction, JD comparison, estimated ATS score, AI feedback, history, exportable report. |
| **C. Skill Gap Analysis** | Working (limited) | Exact set math on 3 hardcoded careers × 5 skills. Duplicates `students` row per run. Missing: synonym normalization, dynamic catalog, proficiency/priorities, historical comparison. |
| **D. Learning Roadmap** | Partial | Filters 12 static skill strings (no URLs) by latest missing skills; saves completion flags. Missing: study hours, experience level, timeline, weekly milestones, prerequisites, projects, regeneration. |
| **E. AI Mock Interview** | Placeholder-level | 2 prompts (`hr`, `technical`) with regex cue matching; answers never persisted. Missing: behavioral/role-specific, difficulty, follow-ups, transparent AI rubric, model answers, history. |
| **F. Coding Practice** | Safe static subset | 15 Python output-tracing questions (exact string match). No unsafe code execution. Missing: code editor, test cases, submission history, topic filter, practice stats, isolated execution policy. |
| **G. Job Recommendations** | Minimal | Local admin post/close + student bookmark. Missing: filters, skill-based match explanations, location, fresher/internship types, application tracking, unbookmark. |
| **H. Progress Dashboard** | Minimal | Latest 50 reports (no pagination/drill-down) + completion summary. Missing: charts, weekly activity, placement readiness overview, next steps. |
| **I. Admin Dashboard** | SQLite-only | Aggregate counts only. Missing: Postgres parity, user/career/skill/coding/resource/job CRUD, AI usage, system health, security audit logs. |

---

## Categorized Findings

### Critical
1. **Incomplete & UTF-16LE `requirements.txt`** (`requirements.txt`) — fresh install cannot boot the backend.
2. **PostgreSQL mode incomplete / no migrations** (`backend/database.py:14-48`, `backend/app.py:23-30`, `backend/auth.py:293-300`) — no DDL, `/prep/*` returns `503`/`404`, `role` hardcoded to `"student"`.
3. **Ephemeral JWT secret in local mode & unvalidated `JWT_SECRET` in Postgres mode** (`backend/tokens.py:11-16`).

### High
4. **No rate limiting + ~128 MiB `scrypt` memory-DoS** (`backend/security.py:12-28`, `backend/auth.py:25,53,145`).
5. **Stateless JWTs with no revocation, logout endpoint, refresh rotation, or session table** (`backend/tokens.py`, `backend/auth.py`, `react-frontend/src/App.jsx:33-37`).
6. **Missing MFA, email verification, password reset, and breached-password screening** (`backend/auth.py`).
7. **Orphaned AI service** (`backend/ai_service.py`) — never imported; lacks 429 vs quota handling, retries/backoff, usage accounting, caching, mock dev mode, and prompt injection defenses.
8. **`run_careerforge.py` is Windows-only & uses ephemeral in-memory DB** (`run_careerforge.py:30-55`).
9. **Silent fallback on `CAREERFORGE_MODE` typos** (`backend/database.py:9`).
10. **Duplicate `students` rows created on every skill analysis** (`backend/database.py:81-105`).
11. **Frontend critical bugs**: `minLength={15}` on Login password (`Auth.jsx:211`), possible `TypeError` when coding list/careers empty (`Coding.jsx:9,23`, `Preparation.jsx:34,36`), hardcoded `API_URL` + `envDir: false` (`api.js:1`, `vite.config.js:6`), unlabeled admin job inputs (`Preparation.jsx:147-148`).
12. **Tests hardcode Windows paths** (`react-frontend/lessons.test.mjs:5`, `tests/browser.mjs:22,46,158`).

### Medium
13. Account enumeration on `POST /auth/register` (`409 Conflict`, `auth.py:115-120`).
14. Unbounded `skills` list/item lengths in `POST /analyze-skills` (`app.py:60-66`).
15. Missing HTTP security headers, `Cache-Control: no-store` gaps, and cleartext defaults (`app.py`, `database.py`, `api.js`).
16. Missing structured security/audit logging (`auth.py`, `preparation.py`, `local_store.py`).
17. Synchronous DOCX parsing inside `async def` route (`preparation.py:103-115`).
18. Exact `Content-Type` equality check on DOCX upload (`preparation.py:105`).
19. `load_dotenv(..., override=True)` clobbering container env vars (`database.py:15-18`).
20. Second unguarded DB connection in `get_current_user` (`auth.py:296-299`).
21. Uncaught `SQLAlchemyError` across `/prep/*` (`preparation.py`).
22. Bare module imports (no package structure) (`backend/app.py:9-15`).
23. Session lost on browser refresh; no global 401 handler; non-JSON error parsing crash in `api.js:15`.
24. WCAG 2.2 AA gaps: no skip link, missing `:focus-visible`, heading skips, progressbar ARIA missing, alert/status role mismatches, table semantics missing.
25. In-memory aggregation of `activity` in `analytics.py`; `GET /reports` lacks pagination and skill details.

### Low
26. Duplicated root `careers.py`/`skill_analyzer.py`, obsolete `frontend/`, stray root `package.json`, unused template assets.
27. `scrypt` parameters not encoded in stored hash (no PHC string).
28. Brittle regex interview rubric (`interview.py`) and keyword matching stripping punctuation (`resume.js`).
29. Hardcoded `en-IN` locale in `Progress.jsx:188`, `en` date formatting, minor CSS inconsistencies.
