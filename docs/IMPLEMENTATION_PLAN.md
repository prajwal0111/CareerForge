# CareerForge Production Implementation Plan

## Phase Overview

| Phase | Goal | Owner Roles | Status |
|---|---|---|---|
| **Phase 0** | Repository audit, threat model, Git checkpoint (`d48e4b6`), architecture docs | Architect + 4 Auditors | **Complete** |
| **Phase 1** | Restructure backend package, Pydantic Settings, SQLAlchemy 2.0 ORM, Alembic migrations, seed data, structured logging, security headers, correlation IDs, UTF-8 `requirements.txt` | Backend + DB + DevOps | In Progress |
| **Phase 2** | Secure Auth (Argon2id + legacy scrypt, HttpOnly cookie sessions, refresh rotation + reuse detection, CSRF, logout/logout-all, email verification, password reset, TOTP MFA, rate limiting) + RBAC + User Mgmt (profile, export, deletion) | Auth + Security + Backend | Pending |
| **Phase 3** | AI provider abstraction (OpenAI / Gemini / Mock, 429 vs quota handling, backoff, prompt versioning, budget/token tracking, caching) + RAG pipeline (chunking, embeddings, ACL-scoped retrieval, citations) | AI/LLM + RAG | Pending |
| **Phase 4** | Modules B–G end-to-end: Resume Analyzer (PDF/DOCX, private storage, JD compare, ATS estimate, export), Skill Gap, Adaptive Roadmap, Mock Interview, Coding Practice (safe isolated-only gate + static trace), Jobs (recommendations, match explain, bookmarks, tracking), Dashboard, Admin | Backend + AI + Security | Pending |
| **Phase 5** | React + TypeScript + Vite + Tailwind + TanStack Query + React Hook Form/Zod + Recharts frontend with dark/light themes, WCAG 2.2 AA accessibility, lazy-loaded routes, all Modules A–I wired | Frontend + UX | Pending |
| **Phase 6** | DevOps & CI/CD: Dockerfiles (non-root), `docker-compose.yml` (PostgreSQL+pgvector, Redis, Backend, Nginx/Frontend), `.env.example`, GitHub Actions, backup/restore script | DevOps | Pending |
| **Phase 7** | Comprehensive test suite: pytest (unit, API, DB, migration, auth, IDOR, security, AI/RAG), Vitest + RTL, Playwright E2E | QA + Security | Pending |
| **Phase 8** | Independent final review (fresh subagents), fix confirmed issues, retest, final docs (`README.md`, `PROJECT_LEARNING_GUIDE.md`, runbooks, release checklist) | Independent Reviewers + Coordinator | Pending |

## Acceptance Gates Between Phases
1. Code compiles/builds cleanly with zero syntax/type errors.
2. Automated tests for the phase pass with real output captured.
3. No unresolved Critical or High findings remain.
4. Git commit checkpoint created after each major milestone.

## Constraints & Safety Rules
- Preserve legacy beta files until replaced and verified; keep `main.py` CLI untouched if not conflicting.
- Never execute untrusted student code on the host server.
- Never invent live job postings, courses, certifications, URLs, or mock AI claims.
- Explicitly label demo data and estimated ATS scores.
- Never deploy publicly, create paid cloud resources, or commit real secrets.
