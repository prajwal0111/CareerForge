# CareerForge — Production Engineering Edition (v2.0)

CareerForge is a secure, full-stack **AI Career & Placement Assistant** engineered for B.Tech CSE students, built with **FastAPI**, **SQLAlchemy 2.0 + Alembic**, **PostgreSQL (+ pgvector)**, **Redis**, and **React + TypeScript + Vite + Tailwind CSS**.

---

## Key Modules Implemented (A–I)

- **A. User Management & Security:** Registration (anti-enumeration `202`), login/logout, logout-all, email verification, password reset, Argon2id hashing (with transparent upgrade from beta `scrypt`), HttpOnly cookie sessions, rotating refresh tokens with reuse detection, CSRF double-submit header, TOTP MFA, rate limiting, profile editing, AI consent toggle, JSON data export, and permanent account deletion.
- **B. AI Resume Analyzer:** Hardened PDF & DOCX upload (extension, MIME, magic bytes, zip-bomb/XXE/macro guards, private UUID storage), section & skill extraction, JD comparison, estimated ATS score (clearly labeled as an estimate), formatting feedback, analysis history, authorized download, and delete.
- **C. Skill Gap Analysis:** Database-driven careers catalog, alias normalization (`ml` → `machine learning`), weighted readiness score, priority recommendations, and paginated history.
- **D. Personalized Learning Roadmap:** Adaptive milestone generation based on career, skills, weekly study hours, level, and timeline; prerequisites, mini-projects, and verified study guides (zero fabricated URLs).
- **E. AI Mock Interview (Text-First):** HR, technical, behavioral, and role-specific tracks with difficulty levels, follow-ups, transparent rubric scoring, model answers revealed after submission, and saved history.
- **F. Coding Practice:** Filterable problem library, hints, explanations, and submission history. **Security invariant:** Arbitrary student code is **never** executed on the FastAPI host (`SANDBOX_ENABLED=false` by default); submissions use safe output-tracing mode.
- **G. Job Recommendations:** Internship/fresher listings with skill match explanations, filters, bookmarks, and application status tracking. Sample records are explicitly labeled `DEMO DATA`.
- **H. Progress Dashboard:** Overall placement readiness, skill trend chart (Recharts), activity summaries, and personalized next steps computed purely from real user records.
- **I. Admin Operations Console:** Server-side RBAC-protected user management, job creation/closing, dataset counts, AI usage/budget telemetry, system health, and security audit logs.
- **Career RAG Assistant:** ACL-scoped hybrid retrieval over curated public guides and private student notes with citations and insufficient-evidence fallback.

---

## Quick Start (Local Development)

### Backend
```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
OpenAPI docs (dev/staging): `http://127.0.0.1:8000/docs`

### Frontend
```bash
cd web
npm install
npm run dev
```
App: `http://localhost:5173` (proxies `/api` to `http://127.0.0.1:8000`)

### Docker Compose (PostgreSQL + pgvector + Redis + Backend + Nginx Web)
```bash
cp .env.example .env
# Edit .env with strong random JWT_SECRET and POSTGRES_PASSWORD
docker compose up --build
```
App: `http://localhost:8080`

---

## Running Tests

```bash
# Backend pytest suite (unit, integration, auth, IDOR, CSRF, RAG ACL, AI guards)
cd backend && ../.venv/bin/pytest -v --cov=app

# Backend lint
cd backend && ../.venv/bin/ruff check app tests

# Frontend typecheck, unit tests, and production build
cd web && npx tsc --noEmit && npm test && npm run build
```

---

## Documentation

- [Beta Audit Report](docs/BETA_AUDIT.md)
- [Security Audit & Threat Model](docs/SECURITY_AUDIT.md)
- [System Architecture, ER & Auth Diagrams](docs/ARCHITECTURE.md)
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md)
- [Operations Runbook & Release Checklist](docs/OPERATIONS_RUNBOOK.md)
- [Project Learning Guide (Viva & Interview Prep)](docs/PROJECT_LEARNING_GUIDE.md)

---

## Known Limitations & Important Disclaimers

- **ATS Scores** are deterministic heuristic estimates, not official employer hiring-system scores.
- **Demo Jobs** are sample listings labeled `DEMO DATA`; connect an authorized job API before live deployment.
- **Coding Sandbox** is intentionally disabled (`SANDBOX_ENABLED=false`) until a dedicated isolated sandbox container/provider is configured.
- **Email delivery** uses dev-token exposure only when `EXPOSE_DEV_TOKENS=true` in `development`/`test`; configure SMTP/transactional email for production.
- **OWASP ASVS 5.0 L2** is used as an engineering verification target, not a formal security certification.
