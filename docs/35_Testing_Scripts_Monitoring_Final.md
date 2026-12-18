# 35 — Testing, Scripts, Monitoring & Final Verification

## PART 1: Testing (`tests/`)

### Test Files Present
| File | Type | Purpose |
|---|---|---|
| `test_api.py` | Integration | Tests all major API endpoints end-to-end |
| `test_stack.py` | Smoke test | Full stack sanity check (DB, Redis, ML service connectivity) |
| `integration/` | Integration suite | Deeper integration tests |
| `unit/` | Unit suite | Isolated unit tests for services and feature extractors |

### Testing Framework: Pytest
- Run: `pytest tests/` from the project root.
- GitHub Actions automatically runs `pytest` on every push.
- Tests create isolated test database sessions that roll back after each test.

### What `test_api.py` Covers
- `POST /api/auth/register` — user creation
- `POST /api/auth/login` — JWT token generation
- `POST /api/scan/url` — URL scan with mock ML response
- `GET /api/scan/history` — returns org scan history
- `POST /api/incidents` — incident creation
- `POST /api/feedback/false-positive` — analyst feedback

### What `test_stack.py` Covers
- Can Flask connect to PostgreSQL?
- Can Flask connect to Redis?
- Is the ML model file loaded and valid?
- Does the feature extractor return the correct number of features?

---

## PART 2: Scripts (`scripts/`)

### `backup.sh`
**Purpose:** PostgreSQL database backup.
**What it does:**
1. Runs `pg_dump` on the PostgreSQL database.
2. Compresses the output with `gzip`.
3. Saves to `/backups/phishing_db_YYYY-MM-DD.sql.gz`.
4. Deletes backups older than 30 days.

### `restore.sh`
**Purpose:** Restore database from backup file.
**What it does:**
1. Accepts a backup filename as argument.
2. Decompresses with `gunzip`.
3. Runs `psql` to restore into the database.

### `check.py`
**Purpose:** Pre-deployment health verification.
**Checks:**
- All required environment variables are set.
- PostgreSQL is reachable.
- Redis is reachable.
- ML model file exists and is readable.
- Required API keys are configured (non-empty).

### `verify_restore.py`
**Purpose:** After restoring from backup, verifies data integrity.
**Checks:**
- Table row counts match expected minimums.
- No critical tables are empty.
- Foreign key relationships are intact.

---

## PART 3: Monitoring (`monitoring/`)

### Prometheus
- **Config:** `monitoring/prometheus/`
- **What it scrapes:** Flask `/metrics` endpoint via `prometheus-flask-exporter`.
- **Metrics collected:**
  - HTTP request count by endpoint and status code.
  - HTTP request latency histogram.
  - Custom: `sha_worker_tasks_total` (Celery task success/failure counts).
  - Custom: `threat_intel_requests_total` (VT/GSB call counts and latency).

### Grafana
- **Config:** `monitoring/grafana/`
- **Dashboards:**
  - Scan throughput (scans per minute).
  - Risk score distribution (how many safe vs phishing per hour).
  - API latency percentiles (p50, p95, p99).
  - Worker queue depth (how backed up are Celery tasks).
  - Threat Intel API health (VT/GSB success rates).

### Prometheus Alerting Rules (`infrastructure/k8s/monitoring/prometheus-rules.yaml`)
Verified alerts configured:
- `HighPhishingRate` — fires if phishing detections spike unexpectedly.
- `WorkerQueueBacklog` — fires if Celery queue depth exceeds threshold.
- `ThreatIntelAPIDown` — fires if both VT and GSB fail for 5+ minutes.
- `HighAPILatency` — fires if p95 response time exceeds 5 seconds.

---

## PART 4: GitHub Actions CI/CD (`.github/`)

### Pipeline Triggers
- On every `push` to any branch.
- On every `pull_request` to `main`.

### Pipeline Steps (Verified from `.github/` directory)
1. **Checkout** code.
2. **Set up Python 3.13.**
3. **Install dependencies** from `requirements.txt`.
4. **Run gitleaks** secret scanner — fails build if secrets found.
5. **Run Pytest** — fails build if any test fails.
6. **Build Docker image** — confirms the container builds cleanly.

---

## PART 5: Final Documentation Verification

### What the docs folder now covers:

| Doc File | Content |
|---|---|
| 01–12 | Engineering history, architecture, evolution, ML, backend, frontend, DB, security, DevOps |
| 13–20 | Placement guides, interview Q&A, cheat sheet, scenarios |
| 21 | Current workflow architecture diagram |
| 22 | Codebase transformation history |
| 23 | All 59 technologies with analogies |
| 24 | Enterprise Hub, SIEM, Phishing Simulator, Feedback Loop |
| 25 | All database models (User, Scan, Incident, Organization, SaaS) |
| 26 | URL Feature Extraction — all 20+ features |
| 27 | Threat Intelligence Engine (VT + GSB + caching + fallback) |
| 28 | DOM Similarity Engine + Explainability System |
| 29 | Complete API reference (all endpoints) |
| 30 | Celery tasks, Incident management, Services layer |
| 31 | Complete file-by-file reference (~98 files) |
| 32 | Authentication, RBAC, API Keys, Google OAuth, V1 vs V2 |
| 33 | Billing, Notifications, Simulation, Cache, SSRF Validator |
| 34 | Frontend page-by-page walkthrough (all 8 pages) |
| 35 | Testing, Scripts, Monitoring, CI/CD |

### Total documentation files: 35 dedicated docs
### Total technologies documented: 59 (source-verified)
### Total API endpoints documented: ~35
### Total database models documented: 5
### Total files in project documented: ~98
### Total features documented: Every working feature found in the codebase
