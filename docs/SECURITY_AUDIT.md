# CareerForge Security Audit & Threat Model

**Date:** 2026-12-30  
**Target Standards:** OWASP ASVS 5.0 Level 2 (verification target — not formal certification), OWASP Top 10 (2021), OWASP API Security Top 10 (2023), OWASP LLM Top 10 (2025).

---

## 1. Threat Model

| Asset / Surface | Key Threats | Controls Required |
|---|---|---|
| User Accounts & Sessions | Credential stuffing, brute force, account enumeration, session hijacking, token reuse after logout, CSRF | Argon2id (with backward-compatible scrypt verification), rate limiting + lockout, HttpOnly/Secure/SameSite cookies + CSRF header, rotating refresh tokens with reuse detection, server-side session revocation, logout-all, TOTP MFA for admins |
| Administrative Actions | Privilege escalation, IDOR, unauthorized dataset/job/user changes | Server-side RBAC permission matrix, deny-by-default, mandatory MFA for admins, audit logging of every privileged action |
| REST APIs | Injection, mass assignment, BOLA/IDOR, resource exhaustion, information disclosure | Parameterized SQLAlchemy ORM queries, strict Pydantic schemas (`extra="forbid"`, max lengths), object-level ownership derived from validated session, rate limits, request body limits, correlation IDs, safe generic error responses |
| Database (PostgreSQL) | Unauthorized access, data leakage, destructive migrations | Least-privileged runtime DB role (separate migration creds), FK/CHECK/UNIQUE constraints, UTC timestamps, encrypted transport in production, backup & restore testing |
| Resume Uploads (PDF/DOCX) | Zip bombs, XXE, VBA macros, malicious PDFs, path traversal, PII leakage, public exposure | Extension + MIME + magic-byte validation, randomized UUID storage names in private directory/S3, strict size & parser limits, hardened expat XML parser, authorized download endpoint only, explicit consent before external AI processing |
| AI / LLM Integration | Prompt injection, PII exfiltration, unbounded cost/tokens, hallucinated credentials/jobs, 429 retry storms | Delimited untrusted input blocks, strict structured JSON output validation, prompt versioning, budget/token tracking, exponential backoff with jitter only on retryable errors (distinguish 429 vs quota/billing), explicit mock mode for dev/tests |
| RAG Pipeline | Cross-user retrieval leakage, poisoned retrieved content overriding instructions | Mandatory `is_public` vs `owner_user_id` scoping in SQL/vector queries, retrieved text framed strictly as untrusted reference data, source citations, uncertainty fallback |
| Coding Practice | Arbitrary code execution (RCE), fork bombs, host filesystem/network escape | **Zero host execution**; server defaults to disabled execution (`SANDBOX_ENABLED=false`) + static output-tracing verification until an isolated sandbox/judging container is explicitly configured |
| External Integrations | SSRF, unverified third-party job scraping | Allowlisted HTTPS hosts only, verified/demo labeled datasets, no unauthorized scraping |

---

## 2. Baseline Findings (Beta `d48e4b6`)

### Clean Controls Already Present
- Parameterized SQL queries throughout (no SQLi).
- React JSX escaping; no `dangerouslySetInnerHTML`/`innerHTML` sinks.
- Hardened in-memory DOCX parser rejecting DTDs, external entities, `vbaproject.bin`, >2 MiB zips, >1 MiB XML, >256 entries.
- No `localStorage`/`sessionStorage` token storage.
- Strict `current_user` scoping on `/reports` and `/prep`; server-side `Depends(admin)`.
- Static output-tracing coding exercises (no `eval`/`exec`/`subprocess`).
- No committed `.env` or hardcoded production secrets.

### Open Gaps Being Remediated

| ID | Severity | Vulnerability | Status |
|---|---|---|---|
| SEC-01 | High | No rate limiting + ~128 MiB `scrypt` memory-DoS | Planned (Phase 2) |
| SEC-02 | High | Stateless JWTs with no revocation, logout, refresh rotation, or session tracking | Planned (Phase 2) |
| SEC-03 | High | Unvalidated `JWT_SECRET` entropy & ephemeral local signing key | Planned (Phase 2) |
| SEC-04 | High | Missing MFA (admins), email verification, password reset, account deletion/export | Planned (Phase 2) |
| SEC-05 | Medium | Account enumeration on `POST /auth/register` (`409`) | Planned (Phase 2) |
| SEC-06 | Medium | Unbounded list/string sizes on `POST /analyze-skills` | Planned (Phase 1/2) |
| SEC-07 | Medium | Missing security headers (`nosniff`, `X-Frame-Options`, `CSP`, `Referrer-Policy`, `HSTS`) and `Cache-Control: no-store` gaps | Planned (Phase 1) |
| SEC-08 | Medium | Missing structured security & admin audit logging | Planned (Phase 2/6) |
| SEC-09 | Medium | Synchronous DOCX parsing in `async def` route | Planned (Phase 4) |
| SEC-10 | Medium | Latent OWASP LLM Top 10 gaps in `ai_service.py` (no length caps, delimiting, usage tracking, or mock mode) | Planned (Phase 4) |
| SEC-11 | Low | `load_dotenv(override=True)` clobbering container env vars | Planned (Phase 1) |
| SEC-12 | Low | Missing FK constraints and `PRAGMA foreign_keys = ON` in SQLite | Planned (Phase 1) |
| SEC-13 | Low | `scrypt` params not encoded in hash (migrating to Argon2id + legacy scrypt verifier) | Planned (Phase 2) |
| SEC-14 | Low | Incomplete DOCX expat handler blocking & exact `Content-Type` match | Planned (Phase 4) |

---

## 3. OWASP ASVS 5.0 L2 Verification Notes

Detailed test evidence and remaining deployment gaps will be appended in Phase 8 after independent security review and automated security test execution. Passing automated tests or scanners does **not** constitute formal OWASP certification.
