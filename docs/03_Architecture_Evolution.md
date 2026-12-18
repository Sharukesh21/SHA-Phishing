# 03 — Architecture Evolution (V0 → V1 → V2)

## Stage 1: Single Script (V0)
```
train_model.py
    └── url_features.py (5 basic features)
    └── rf_url_model.pkl (saved model)
```
**No API. No database. No frontend. Just a Python script and a .pkl file.**

---

## Stage 2: Flask Monolith (V1)

```
backend_legacy/
    app/
        api/
            auth.py          ← Login/Register added
            scanner.py       ← Single endpoint: POST /api/scan/url
        models/
            user.py          ← Users table
            scan.py          ← Scans table
        services/
            scanner_service.py   ← Calls ML model, saves to DB
            auth_service.py      ← V1: direct DB queries
        ml/
            inference/predictor.py  ← Loads .pkl, runs prediction
frontend_legacy/
    login/index.html
    dashboard/index.html
```

**What V1 could do:**
- User login/register
- Paste URL → get phishing score
- View scan history
- VirusTotal API integration (sequential, blocking)

**What V1 could NOT do:**
- Handle concurrent users without crashing
- Scan emails
- Render JavaScript pages
- Support multiple organizations
- Auto-retrain its ML model

---

## Stage 3: Distributed V2 (Current)

```
backend_legacy/               ← Flask API Gateway
    app/
        api/                  ← 8 API modules (auth, scanner, incidents, feedback...)
        controllers/v1/       ← Enterprise controllers (billing, api-keys, notifications)
        services/             ← 11 service classes
        models/               ← 5 database models
        tasks/                ← 3 Celery task modules
        feature_extractors/   ← URL + Email feature extraction
        similarity_engine/    ← DOM brand comparison
        sandbox/              ← JS execution sandbox
        threat_intelligence/  ← VirusTotal + GSB concurrent engine
        dataops/              ← auto_retrain.py + threat_feed_ingester.py
        utils/                ← explainability, SSRF, metrics, logging

ml-service_legacy/            ← FastAPI ML Microservice
    core/predictor.py
    mlops/pipeline.py
    mlops/scheduler.py

frontend_legacy/              ← 8 HTML pages
    login/ dashboard/ email/ history/ reports/ settings/ enterprise/ training/

apps/extension/               ← Chrome Extension (Manifest V3)

infrastructure/
    terraform/                ← AWS IaC
    k8s/helm/                 ← Kubernetes Helm charts
    clickhouse/               ← Analytics DB schema

datasets/                     ← 10 training CSV files
```

---

## Key Architectural Evolutions

### Evolution 1: auth_service.py → auth_service_v2.py
V1 auth directly queried SQLAlchemy models. V2 introduced the **Repository Pattern** — data access separated into `UserRepository` and `ApiKeyRepository`. Added Google OAuth and API key support.

### Evolution 2: Sequential → Concurrent Threat Intel
VirusTotal and Google Safe Browsing were originally called one after the other (worst case: 15 seconds). Refactored to `ThreadPoolExecutor(max_workers=2)` — worst case now 10 seconds.

### Evolution 3: Synchronous → Async Visual Scanning
Playwright originally ran on the Flask API thread and caused OOM crashes. Moved to a dedicated Celery queue `sha.visual` with `Semaphore(3)` to limit concurrent browser instances.

### Evolution 4: Single-Tenant → Multi-Tenant
`organization_id` column added to `users`, `scans`, and `incidents` tables via Flask-Migrate. Every query now filters by tenant. Two migration files prove this happened in phases: `3d29225adcaf` and `b639e4aa632d`.

### Evolution 5: Static Model → Live MLOps
The original model was trained once and never updated. `auto_retrain.py` and `threat_feed_ingester.py` were added to create a continuous improvement loop. `ml_registry.json` tracks the current model version, feature schema, and SHA-256 checksum.

### Evolution 6: Inbox Integration (Phase 9–10 Migration)
The `b639e4aa632d_enterprise_phase9_10.py` migration created two new tables:
- `inbox_integrations` — connects organization email accounts (Gmail, Outlook) for passive scanning
- `siem_webhooks` — stores SIEM webhook configurations per organization

This is visible proof that the project grew organically and each phase added real database schema changes.
