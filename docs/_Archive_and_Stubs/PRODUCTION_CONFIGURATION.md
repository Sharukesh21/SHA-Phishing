# Production Configuration Checklist

This checklist tracks the externalized configuration parameters required to deploy the system securely. **No secrets are stored here.**

- [x] **Production Database**: `DATABASE_URL` (postgresql://...) configured safely without fallback to SQLite.
- [x] **Redis**: `REDIS_URL` configured for Celery broker and rate-limiting.
- [x] **Celery**: Configured in `docker-compose.yml` to scale worker processes as needed.
- [x] **Secret Management**: `.env` file securely mapped at runtime, explicitly ignored in `.gitignore` and `.gitleaks.toml`.
- [x] **JWT/Security Keys**: `JWT_SECRET_KEY` and Flask `SECRET_KEY` cryptographically generated and injected via env vars.
- [x] **Threat Intelligence**: `VT_API_KEY` and `GSB_API_KEY` injected. System gracefully degrades if missing.
- [x] **CORS**: Strictly limited to verified frontend origins; wildcard (`*`) explicitly rejected for credentialed routes.
- [x] **HTTPS/TLS**: NGINX configured as reverse proxy handling TLS termination.
- [x] **Logging**: Gunicorn and Flask output to stdout/stderr, securely captured by the orchestrator.
- [x] **Monitoring**: `/metrics` endpoint exposed for Prometheus, `/health/live` for orchestration probes.
- [x] **Rate Limits**: Configured natively using `Flask-Limiter` hitting Redis.
- [x] **Backup**: `BACKUP_PASSWORD` securely stored; cron triggers `scripts/backup.sh`.
- [x] **ML Model**: `phishing-rf-url-v*` pickled artifact loaded immutably on startup.
- [x] **Deployment**: Handled via `docker-compose.enterprise.yml` passing strict CI/CD gates.
