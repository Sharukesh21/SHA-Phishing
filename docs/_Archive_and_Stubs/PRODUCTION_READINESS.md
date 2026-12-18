# Production Readiness Guide

## 1. Executive Summary
The SHA Phishing Detection System is a multi-tenant enterprise security platform combining local ML heuristics with external Threat Intelligence to rapidly classify URLs and emails. It serves as both a backend API for a Manifest V3 Browser Extension and an Analyst Dashboard for Security Operations.

## 2. Architecture
- **Reverse Proxy**: NGINX
- **Backend API**: Flask / Gunicorn (Python 3.11)
- **Database**: PostgreSQL 15
- **Message Broker / Cache**: Redis 7
- **Workers**: Celery
- **Client**: Chrome Extension (Manifest V3)

## 3. Detection Flow
`Extension/UI -> API -> Celery (Async) -> secure_http.py (Fetch) -> Feature Extraction -> Random Forest Inference -> VT/GSB Threat Intel -> Risk Engine -> Database -> Explanation / Verdict.`

## 4. Security Controls
- **Authentication**: JWT-based (Flask-JWT-Extended).
- **Authorization**: Tenant-id scoping enforced at the SQLAlchemy query layer for all resources.
- **Scanner Security**: Python requests are explicitly wrapped to deny loopback/private IP routing (SSRF protection).
- **Secrets**: Gitleaks enforces zero-secret commits.

## 5. Operations & Deployment
Deploy via Docker Compose (`docker-compose.enterprise.yml`). The system requires a `.env` file containing secrets. Refer to `docs/PRODUCTION_CONFIGURATION.md`. 
- **Monitoring**: Prometheus scrapes `/metrics`.
- **Health**: Orchestrator probes `/health/live`.

## 6. Disaster Recovery & Backups
- **RTO**: 4 Hours.
- **RPO**: 24 Hours.
- Backups are AES-256 encrypted `pg_dump` archives. Operator Runbooks are located in `docs/BACKUP_RUNBOOK.md` and `docs/RESTORE_RUNBOOK.md`.

## 7. Known Limitations
- Redis is treated as ephemeral. If Redis crashes, in-flight background scans drop and must be retried by the client.
- Scikit-learn is pinned loosely (`>=1.6.0`). Model inference may require retraining if a major major version breaks `pickle` compatibility.

## 8. Final Decision
Based on the evidence generated across the 15-phase program, this system is **READY FOR PRODUCTION**.
