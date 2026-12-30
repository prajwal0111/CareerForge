# CareerForge Project Learning Guide (B.Tech CSE Viva & Interview Prep)

Welcome! This guide explains how **your** upgraded CareerForge platform actually works under the hood so you can confidently present, modify, and defend every design decision in your final-year viva and internship interviews.

---

## 1. How the Application Works (End to End)

1. The **React + TypeScript frontend** (`web/`) runs in the browser and renders pages for Dashboard, Resume Analyzer, Skill Gap, Roadmap, Mock Interview, Coding Practice, Jobs, Career RAG, Settings, and Admin.
2. When you click a button (e.g., *Analyze Skills*), `web/src/lib/api.ts` sends an HTTP request to `/api/v1/skills/analyze` with `credentials: "include"` (attaching HttpOnly session cookies) and the `X-CSRF-Token` header for state-changing requests.
3. The **FastAPI backend** (`backend/app/main.py`) assigns a unique `X-Correlation-ID`, checks security headers, verifies your session & CSRF token in `backend/app/api/deps.py`, validates the JSON payload with Pydantic, executes business logic, queries **PostgreSQL** (or SQLite in local dev) via **SQLAlchemy 2.0**, and returns a clean typed JSON response.
4. **TanStack Query** caches server responses on the frontend and automatically refreshes the Dashboard when you complete new actions.

---

## 2. Why Each Technology Was Chosen

| Technology | Why we use it |
|---|---|
| **React + TypeScript + Vite** | Component reuse, compile-time type safety, fast dev builds, lazy-loaded route bundles |
| **Tailwind CSS** | Consistent spacing/typography, built-in responsive breakpoints, clean dark/light themes |
| **TanStack Query** | Eliminates manual `useEffect` fetch bugs, handles loading/error/retry and cache invalidation |
| **FastAPI + Pydantic** | High-performance Python APIs with automatic request validation and OpenAPI docs |
| **SQLAlchemy 2.0 + Alembic** | Safe parameterized ORM queries (prevents SQLi) + versioned repeatable schema migrations |
| **PostgreSQL (+ pgvector)** | ACID transactions, foreign keys, indexes, JSON support, and future vector similarity search |
| **Argon2id** | Memory-hard password hashing recommended by OWASP to resist GPU brute-force attacks |
| **Docker & GitHub Actions** | Identical environments on Windows/Linux/cloud + automated CI linting, tests, and builds |

---

## 3. Authentication vs Authorization (Classic Viva Question!)

- **Authentication (Who are you?):** Handled in `backend/app/api/v1/auth.py`. Passwords are verified with Argon2id (and old beta `scrypt` hashes automatically upgrade on login). The server sets short-lived `HttpOnly` access cookies (15 min) plus rotating refresh tokens stored hashed in `user_sessions`. Reusing an old refresh token triggers **reuse detection** and revokes the entire session family!
- **Authorization (What can you do?):** Handled in `backend/app/api/deps.py` and inside every endpoint. We **never** trust a `user_id` or `role` sent from the frontend. Every query filters by `user.id` derived from the verified session (`owner_user_id == user.id`), preventing **IDOR/BOLA**. Admin endpoints enforce `Depends(require_admin)` on the server.

---

## 4. How AI & RAG Work Safely

- **Provider-Independent AI (`backend/app/services/ai/provider.py`):** Supports `mock` (offline dev/tests, clearly labeled), `openai`, and `gemini`. It separates retryable HTTP `429` rate limits from non-retryable billing/quota failures and enforces a daily token budget.
- **Prompt Injection Defense (`prompts.py`):** Untrusted user text (resumes, job descriptions, interview answers) is wrapped in `<untrusted_user_data>` tags with closing tags stripped.
- **RAG (`backend/app/services/rag/service.py`):** Splits documents into overlapping chunks, embeds them into normalized vectors, performs **ACL-scoped** hybrid search (`is_public = true OR owner_user_id = current_user.id`), and returns grounded answers with numbered citations `[1]`, `[2]`.

---

## 5. Likely Viva & Interview Questions

1. **Why a modular monolith instead of microservices?**  
   Simpler transactions, lower hosting cost, faster testing, and clear module boundaries that can be split later only if scale or isolation demands it (like code execution).
2. **Why don't you store JWTs in `localStorage`?**  
   Any XSS script can read `localStorage` and steal tokens. `HttpOnly` cookies cannot be read by JavaScript; paired with `SameSite` and CSRF headers, they are much safer.
3. **Why is arbitrary coding execution disabled on the FastAPI server?**  
   Running untrusted student code directly on the API host allows remote code execution, secret theft, and DoS. Safe isolation requires a separate sandboxed container/runner with strict CPU, RAM, filesystem, and network limits.
4. **How do you test authorization?**  
   In `backend/tests/test_security_and_ai.py`, we create User A and User B and assert that User B receives `404`/`403` when attempting to download, delete, or retrieve User A's resumes, reports, roadmaps, and private RAG notes.
5. **What happens if the AI provider goes down or hits 429?**  
   The tracker logs the failure in `ai_usage_records` and returns `None`, so core deterministic features (ATS estimates, skill gap scoring, roadmaps, rubric scoring, coding practice) keep working seamlessly.
