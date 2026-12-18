# Release Notes — SHA Phishing Detection System v5.0.0 (Production Release)

## Overview
This is the **First Production Release (v5.0.0)** of the fully hardened SHA Phishing Detection System. Following a rigorous 15-phase enterprise hardening program, the initial prototype has been transformed into a secure, highly-available, multi-tenant enterprise SOC tool.

## Major Changes
- **Database Architecture**: Completely migrated from ephemeral SQLite to robust PostgreSQL (`aegis_db`).
- **Security Hardening**: Enforced Tenant Isolation across all APIs. Fixed critical IDOR and JWT validation bugs. 
- **Secure Scanning**: Built `secure_http.py` to prevent SSRF, DNS rebinding, and malicious large-payload attacks during dynamic URL analysis.
- **Incident Management**: Implemented a strict uppercase state machine (`NEW` -> `ACKNOWLEDGED` -> `RESOLVED`) allowing analysts to track phishing investigations without data corruption.
- **Explainability**: Detection verdicts are now deterministically tied to actual feature extraction (e.g., matching `count_hyphens` or `has_brand_impersonation` directly to ML weights).
- **Extension**: Fully upgraded to Chrome Manifest V3 with a strict CSP.

## Operational & DevOps Improvements
- **CI/CD**: Full GitHub Actions pipeline enforcing SAST, SCA, Secret Scanning, and a mandatory 62-test Detection Regression gate.
- **Observability**: Added `/health/live`, `/health/ready`, and `/metrics` (Prometheus) endpoints.
- **Disaster Recovery**: Nightly AES-256 encrypted `pg_dump` backups configured via `scripts/backup.sh` with a validated restore and integrity verification pipeline (`verify_restore.py`).

## Known Limitations
- The system gracefully degrades to local ML heuristics if external Threat Intel (VirusTotal/GSB) is rate-limited.
- Large DOM payload analysis is capped at 10 seconds / 2MB to prevent memory exhaustion; partial DOM structures are used for extraction in those edge cases.

## Deployment Requirements
See `docs/PRODUCTION_CONFIGURATION.md`. Requires Docker Engine, Docker Compose, and a securely managed `.env` file containing `BACKUP_PASSWORD` and `SECRET_KEY`.
