# CareerForge Production Architecture

## 1. Architectural Style

CareerForge uses a **modular monolith** built on **FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL (+ optional pgvector)** and a **React + TypeScript + Vite** SPA. For local development and unit tests, SQLAlchemy also supports SQLite cleanly without changing business logic or disabling features—all modules (including `/prep`, admin, jobs, AI, RAG, and audit logs) work identically on both PostgreSQL and SQLite.

Separate microservices are intentionally avoided until load or isolation requires them (the only exception is coding execution, which **never** runs inside the FastAPI host process).

---

## 2. System Diagram

```mermaid
flowchart LR
    Browser["React + TypeScript SPA<br/>(Vite / Tailwind / TanStack Query)"]
    Proxy["Reverse Proxy (Nginx)<br/>HTTPS / CSP / Security Headers"]
    API["FastAPI Modular Monolith<br/>(/api/v1/*)"]
    DB[("PostgreSQL 16 + pgvector<br/>(SQLite for dev/tests)")]
    Redis[("Redis<br/>(optional rate limit / cache)")]
    Store[("Private Object Storage<br/>(Local private dir / S3)")]
    LLM["AI Provider Layer<br/>(OpenAI / Gemini / Mock)"]
    Sandbox["External Sandbox Runner<br/>(disabled by default)"]

    Browser -->|"HttpOnly Cookie + CSRF Header"| Proxy
    Proxy --> API
    API --> DB
    API -.-> Redis
    API --> Store
    API --> LLM
    API -.-> Sandbox
```

---

## 3. Backend Package Structure (`backend/app/`)

```text
backend/
  alembic/               # Alembic migrations (versioned schema)
  alembic.ini
  app/
    core/
      config.py          # Pydantic Settings (fail-fast secrets, env profiles)
      security.py        # Argon2id + legacy scrypt hashing, JWT/cookie helpers, CSRF, TOTP MFA
      logging.py         # Structured JSON logging with PII/secret redaction & correlation IDs
      rate_limit.py      # Sliding-window / token-bucket limiter (in-memory or Redis)
      errors.py          # Centralized exception handlers & safe JSON responses
    db/
      session.py         # SQLAlchemy engine, pooling, SessionLocal, FK pragma for SQLite
      base.py            # DeclarativeBase + UTC timestamp mixins
      models.py          # Normalized ORM models (all 20+ entities)
      seed.py            # Idempotent starter seed (careers, skills, resources, coding, demo jobs, RAG corpus)
    schemas/             # Strict Pydantic v2 request/response schemas
    services/
      auth_service.py    # Register, verify email, login, MFA, refresh rotation, reuse detection, reset, logout
      storage_service.py # Private local/S3 file storage with randomized UUID names
      resume_service.py  # Hardened PDF/DOCX extraction, section/skill detection, JD comparison, ATS estimate
      skill_service.py   # Deterministic skill-gap computation + historical comparisons
      roadmap_service.py # Adaptive roadmap generator (hours, timeline, level, prereqs, resources)
      interview_service.py # Multi-type mock interview with transparent rubric & optional AI grading
      coding_service.py  # Problem bank, filters, static trace mode, isolated sandbox policy gate
      job_service.py     # Verified/demo job recommendations, skill match explanations, bookmarks, tracking
      analytics_service.py # Student progress dashboard & admin telemetry
      ai/
        provider.py      # Provider-independent LLM interface (OpenAI, Gemini, Mock)
        prompts.py       # Versioned prompt templates & prompt-injection delimiters
        tracker.py       # Token/cost accounting, budgets, graceful degradation
      rag/
        service.py       # Chunking, embeddings (hash/local or provider), hybrid cosine search, citations
    api/
      deps.py            # get_db, get_current_user, require_role, require_csrf
      v1/
        router.py        # Aggregates all /api/v1 routers
        auth.py
        users.py
        resumes.py
        skills.py
        roadmaps.py
        interviews.py
        coding.py
        jobs.py
        dashboard.py
        rag.py
        admin.py
        health.py
    main.py              # FastAPI app factory, middleware, security headers, CORS, OpenAPI
  tests/                 # Pytest unit, integration, authz/IDOR, security, AI/RAG tests
```

---

## 4. Authentication & Session Design

**Decision:** First-party authentication (over external managed auth) is selected so students can run CareerForge completely offline/locally in Docker or SQLite with zero paid vendor lock-in, full transparency for a B.Tech CSE portfolio/viva, and complete control over RBAC, MFA, and data residency.

- **Passwords:** Argon2id (`argon2-cffi`) with transparent verification & upgrade of legacy `scrypt$<salt>$<hex>` hashes.
- **Sessions:** HttpOnly, `SameSite=Lax` (or `Strict` in same-origin prod), `Secure` (in production) cookies for:
  - Short-lived `cf_access` JWT (15 min, HS256 with validated ≥32-byte secret, `jti`, `sid`, `role`).
  - Opaque rotating `cf_refresh` token (hashed with SHA-256 in `refresh_sessions` table; reuse detection revokes the entire token family).
- **CSRF:** Double-submit `cf_csrf` cookie + `X-CSRF-Token` header verified on all state-changing cookie-authenticated requests.
- **Bearer fallback:** Still supported for API clients / Swagger UI / automated tests via `Authorization: Bearer <token>`.
- **MFA:** Optional TOTP (RFC 6238) setup/verify/disable for all users; enforced gate for privileged admin mutations when enabled.

```mermaid
sequenceDiagram
    participant U as Browser SPA
    participant A as FastAPI /api/v1/auth
    participant DB as Database

    U->>A: POST /login (email, password, optional totp)
    A->>DB: Lookup user + verify Argon2id/scrypt
    A->>DB: Insert UserSession (token_family, refresh_hash)
    A-->>U: 200 Set-Cookie cf_access (HttpOnly), cf_refresh (HttpOnly), cf_csrf
    U->>A: POST /resumes/upload (Cookie + X-CSRF-Token)
    A->>A: Verify JWT + active session + CSRF header
    A-->>U: 201 Created
    U->>A: POST /auth/refresh (cf_refresh cookie)
    A->>DB: Validate hash; rotate refresh_hash (revoke family if reused)
    A-->>U: 200 New cookies
    U->>A: POST /auth/logout-all
    A->>DB: Revoke all sessions for user
    A-->>U: 200 Clear cookies
```

---

## 5. Authorization Permission Matrix

| Capability | Anonymous | Student | Admin |
|---|---|---|---|
| Health / careers / public coding metadata | Allow | Allow | Allow |
| Register / login / verify email / forgot & reset password | Allow | Allow | Allow |
| Own profile, data export, account deletion, sessions, MFA | Deny | Allow (self only) | Allow (self only) |
| Resumes, analyses, skill gaps, roadmaps, interviews, submissions, saved jobs, applications, dashboard | Deny | Allow (owner only) | Allow (owner only) |
| Public RAG career knowledge query | Deny | Allow (`is_public=true` + own docs) | Allow |
| Manage users, careers, skills, coding problems, resources, jobs | Deny | Deny (`403`) | Allow |
| View system health, AI usage, audit logs, aggregate analytics | Deny | Deny (`403`) | Allow |
| Modify another user's private resources | Deny | Deny (`403`/`404`) | Deny (`403`/`404`) |

---

## 6. Entity-Relationship Overview

```mermaid
erDiagram
    USERS ||--o| USER_PROFILES : has
    USERS ||--o{ USER_SESSIONS : owns
    USERS ||--o{ AUTH_TOKENS : receives
    USERS ||--o{ RESUMES : uploads
    RESUMES ||--o{ RESUME_ANALYSES : produces
    CAREERS ||--o{ CAREER_SKILLS : requires
    SKILLS ||--o{ CAREER_SKILLS : mapped_to
    USERS ||--o{ SKILL_GAP_REPORTS : generates
    CAREERS ||--o{ SKILL_GAP_REPORTS : targets
    USERS ||--o{ LEARNING_ROADMAPS : follows
    LEARNING_ROADMAPS ||--o{ ROADMAP_MILESTONES : contains
    USERS ||--o{ INTERVIEW_SESSIONS : takes
    INTERVIEW_SESSIONS ||--o{ INTERVIEW_ANSWERS : records
    CODING_PROBLEMS ||--o{ CODING_SUBMISSIONS : receives
    USERS ||--o{ CODING_SUBMISSIONS : submits
    JOBS ||--o{ SAVED_JOBS : bookmarked
    JOBS ||--o{ JOB_APPLICATIONS : tracked
    USERS ||--o{ SAVED_JOBS : saves
    USERS ||--o{ JOB_APPLICATIONS : applies
    USERS ||--o{ AI_USAGE_RECORDS : consumes
    USERS ||--o{ AUDIT_LOGS : triggers
    RAG_DOCUMENTS ||--o{ RAG_CHUNKS : splits
```
