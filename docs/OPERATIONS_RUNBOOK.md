# CareerForge Operations Runbook & Production Release Checklist

## 1. Operational Runbooks

### Database Connection Failures
1. Check container/service health: `docker compose ps db` and `curl http://localhost:8000/api/v1/health/ready`.
2. Inspect DB logs: `docker compose logs --tail=100 db`.
3. Verify `DATABASE_URL` credentials and pool exhaustion; restart backend cleanly if stale connections persist.

### AI Provider Outages / HTTP 429 Rate Limits
1. Open **Admin Console → AI Usage** or query `ai_usage_records` for `error_code` (`rate_limited` vs `quota_exceeded`).
2. `rate_limited` (transient 429): retries automatically with exponential backoff + jitter.
3. `quota_exceeded` (billing/quota): do **not** retry blindly. Set `AI_PROVIDER=mock` temporarily or resolve provider quota; deterministic features remain online.

### High Error Rates / Failed Deployment
1. Filter structured JSON logs by `correlation_id` from the client's `X-Correlation-ID` response header.
2. Roll back to the previous Git tag/image: `git checkout <prev-tag> && docker compose up -d --build`.
3. If a migration caused the issue, roll back one step inside a verified backup window: `alembic downgrade -1`.

### Credential Compromise
1. Immediately rotate `JWT_SECRET` (invalidates all active access tokens) and revoke all rows in `user_sessions`.
2. Rotate `POSTGRES_PASSWORD`, `OPENAI_API_KEY`, and `GEMINI_API_KEY`.
3. Review `audit_logs` for suspicious logins or `admin.*` actions.

### Backup & Restore Verification
```bash
./scripts/backup_db.sh ./backups
# Test restore on a staging DB copy (never overwrite live prod blindly):
./scripts/restore_db.sh ./backups/careerforge_<timestamp>.sql.gz
```

---

## 2. Production Release Checklist

- [ ] `APP_ENV=production`, `DEBUG=false`, `EXPOSE_DEV_TOKENS=false`
- [ ] `JWT_SECRET` generated with `openssl rand -hex 32` (≥ 64 hex chars)
- [ ] PostgreSQL credentials use a **least-privileged runtime role** (never superuser)
- [ ] HTTPS enabled at reverse proxy with valid TLS cert and `COOKIE_SECURE=true`
- [ ] `CORS_ORIGINS` restricted to exact HTTPS domain(s)
- [ ] `SANDBOX_ENABLED=false` unless a dedicated isolated sandbox service is verified
- [ ] `alembic upgrade head` verified against a copy of existing data
- [ ] Backup & restore tested
- [ ] `pytest`, `ruff`, `tsc --noEmit`, `vitest`, `npm run build` all passing in CI
- [ ] Independent security review completed and High/Critical issues resolved
- [ ] Privacy notice & Indian DPDP Act compliance reviewed with legal/mentor guidance before public launch
