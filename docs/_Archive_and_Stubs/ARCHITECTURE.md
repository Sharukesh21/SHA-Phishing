# SHA Phishing Detection System — Real Architecture (Phase 3)

> **Important:** This document reflects the **actual runtime architecture** as
> verified in Phase 3. Do not update based on aspirational designs. Update only
> when real code changes are made.

---

## Top-Level Directory Layout

```
phishing/
├── backend_legacy/          ← Active Flask backend (CANONICAL)
├── frontend_legacy/         ← Active HTML/JS frontend (CANONICAL)
├── apps/
│   └── extension/           ← Chrome extension (ACTIVE)
├── datasets/                ← Training data (CSV files, offline use)
├── docs/                    ← Architecture documentation (this dir)
├── ml-service_legacy/       ← Standalone FastAPI ML microservice (optional, offline)
├── start_aegis.bat          ← Dev launcher script
└── .env                     ← Root environment (SQLite DB path override)
```

> `apps/web/` (Vite/React SPA) was confirmed **inactive** and removed in Phase 3.

---

## Real Data-Flow Diagram

```
User
 └─ Browser (frontend_legacy served by Flask at localhost:5000)
      ↓  HTTP request (relative URL, e.g. /api/scan/url)
 Flask Application  (backend_legacy/app/__init__.py)
      ↓  JWT validated by @jwt_required()
 API Layer  (app/api/* + app/controllers/v1/*)
      ↓  Service call
 Application Services  (app/services/*)
      ↓  Calls detection pipeline
 ScannerService  (app/services/scanner_service.py)  ← CORE, DO NOT MODIFY
      ↓  HTTP (fast path) or pickle (fallback)
 ML Inference  (app/ml/inference/predictor.py + rf_url_model.pkl)
      ↓  Features from
 Feature Extractors  (app/feature_extractors/*.py)
      ↓  Threat intel enrichment
 ThreatIntelManager  (app/threat_intelligence/intel_manager.py)
      ↓  Persists result via SQLAlchemy
 Database (SQLite in dev / PostgreSQL in prod)
      ↓  JSON response
 API Layer returns result
      ↓
 Frontend / Extension displays result
```

---

## Frontend

| Item | Detail |
|---|---|
| **Entry Point** | `frontend_legacy/index.html` (served as Flask static root) |
| **Routing** | Directory-based HTML pages (no SPA router) |
| **API Client** | `frontend_legacy/assets/js/aegis_api.js` — single canonical client |
| **Auth State** | `localStorage` (`access_token` JWT) managed by `aegis_api.js` |
| **Dashboard** | `frontend_legacy/dashboard/index.html` + `assets/js/dashboard.js` |
| **Scan Page** | `frontend_legacy/dashboard/index.html` (inline scan form) |
| **History** | `frontend_legacy/history/index.html` |
| **Email Analysis** | `frontend_legacy/email/index.html` |
| **Reports** | `frontend_legacy/reports/index.html` |
| **Settings** | `frontend_legacy/settings/index.html` |
| **Billing** | `frontend_legacy/billing/index.html` |
| **Enterprise** | `frontend_legacy/enterprise/index.html` |
| **Admin** | `frontend_legacy/admin/index.html` |
| **Login** | `frontend_legacy/login/index.html` |

**API URL convention:** All API calls use `_API_HOST` (empty string) so requests
resolve relative to the current host (`localhost:5000` in dev). The two namespaces are:
- `API_BASE_URL = /api` — auth, scan, reports, extension
- `API_BASE_V1 = /api/v1` — billing, enterprise, admin, api-keys, notifications

---

## Backend

### Entry Points

| File | Purpose |
|---|---|
| `backend_legacy/run.py` | WSGI/development entry point (`python run.py`) |
| `backend_legacy/app/__init__.py` | Flask application factory `create_app()` |
| `backend_legacy/config/settings.py` | Configuration class hierarchy |

### API Layer

| Blueprint | URL Prefix | File | Responsibility |
|---|---|---|---|
| `auth_bp` | `/api/auth` | `app/api/auth.py` | Register, login, /me, Google OAuth, config |
| `scanner_bp` | `/api/scan` | `app/api/scanner.py` | URL scan, email scan, job result polling |
| `reports_bp` | `/api/reports` | `app/api/reports.py` | Stats, history, CSV, health, ready, blocklist |
| `extension_bp` | `/api/extension` | `app/api/extension.py` | Extension-specific endpoints |
| `api_keys_bp` | `/api/v1/api-keys` | `app/controllers/v1/api_keys_controller.py` | API key CRUD |
| `notifications_bp` | `/api/v1/notifications` | `app/controllers/v1/notifications_controller.py` | User notifications |
| `dashboard_bp` | `/api/v1/dashboard` | `app/controllers/v1/dashboard_controller.py` | Dashboard stats, timeline, recent activity |
| `billing_bp` | `/api/v1/billing` | `app/controllers/v1/billing_controller.py` | Billing/Razorpay checkout |
| `enterprise_bp` | `/api/v1/enterprise` | `app/controllers/v1/enterprise_controller.py` | Simulations, webhooks, SIEM, inbox |
| `admin_bp` | `/api/v1/admin` | `app/controllers/v1/admin_controller.py` | Users, flags, audit logs (admin-only) |

> **Note on `/api/reports/stats` vs `/api/v1/dashboard/stats`:**
> These are two distinct endpoints with overlapping but different responses.
> The frontend dashboard page (`dashboard.js`) calls `/api/reports/stats`.
> The `dashboard_controller.py` at `/api/v1/dashboard/stats` is used by other
> consumers (e.g. extension, future consumers). Both query the same `Scan` table.

### Services Layer

| Service | File | Responsibility |
|---|---|---|
| `AuthService` | `app/services/auth_service.py` | User registration, login, JWT, Google OAuth |
| `ApiKeyService` (class also named AuthService) | `app/services/auth_service_v2.py` | API key generation, validation, revocation |
| `ScannerService` | `app/services/scanner_service.py` | **CORE** — URL/email phishing detection pipeline |
| `CacheService` | `app/services/cache_service.py` | Redis abstraction with in-memory fallback |
| `BillingService` | `app/services/billing_service.py` | Razorpay subscription management |
| `InboxService` | `app/services/inbox_service.py` | OAuth email inbox scanning |
| `NotificationService` | `app/services/notification_service.py` | In-app user notifications |
| `SiemService` | `app/services/siem_service.py` | SIEM webhook integration |
| `SimulationService` | `app/services/simulation_service.py` | Phishing simulation campaigns |
| `VisualScanService` | `app/services/visual_scan_service.py` | Visual/screenshot-based URL inspection |

### Detection Pipeline (CORE — DO NOT MODIFY)

```
ScannerService.scan_url(url)
    ├─ _call_ml_service("/predict/url") → FastAPI microservice OR local pkl fallback
    │      └─ app/ml/inference/predictor.py  → rf_url_model.pkl
    ├─ Feature extraction → app/feature_extractors/url_features.py
    ├─ Heuristic detection (built into scanner_service.py)
    ├─ DOM similarity → app/similarity_engine/dom_similarity.py
    ├─ Threat intelligence → app/threat_intelligence/intel_manager.py
    └─ Persist result → app/models/scan.py (Scan ORM model)
```

```
ScannerService.scan_email(content)
    ├─ _call_ml_service("/predict/email") → FastAPI microservice OR heuristics
    ├─ Feature extraction → app/feature_extractors/email_features.py
    └─ Persist result → app/models/scan.py
```

### ML Components (CORE — DO NOT MODIFY)

| Component | File | Purpose |
|---|---|---|
| Predictor | `app/ml/inference/predictor.py` | Loads pickle model, runs inference |
| Model | `app/ml/saved_models/rf_url_model.pkl` | Trained Random Forest classifier |
| Training script | `app/ml/training/train_model.py` | Offline retraining script (not run at startup) |
| Dataset fetcher | `app/ml/fetch_live_datasets.py` | Offline dataset download utility |

### Database

| Model | File | Table | Purpose |
|---|---|---|---|
| `User` | `app/models/user.py` | `users` | Users, roles, tier, organization |
| `Scan` | `app/models/scan.py` | `scans` | All phishing scan results |
| `Organization`, `FeatureFlag`, `AuditLog`, `ApiKey`, `Notification` | `app/models/saas.py` | Multiple | SaaS multi-tenancy, features, audit, API keys |
| Enterprise models | `app/models/enterprise.py` | Multiple | Simulations, webhooks, inbox, SIEM config |

**Database Connection:** Flask-SQLAlchemy via `app/__init__.py → db.init_app(app)`.
Dev default: `sqlite:///phishing.db` (in `backend_legacy/instance/`).
Production: `DATABASE_URL` env var (PostgreSQL).

### Repositories

| File | Purpose |
|---|---|
| `app/repositories/base_repository.py` | Generic CRUD base class |
| `app/repositories/api_key_repository.py` | ApiKey-specific queries |

### Background Workers (Celery)

| Task File | Tasks | Purpose |
|---|---|---|
| `app/tasks/scan_tasks.py` | `async_scan_url`, `async_scan_email` | Async phishing scan jobs |
| `app/tasks/ml_tasks.py` | Model evaluation, batch scoring | ML evaluation utilities |
| `app/tasks/inbox_tasks.py` | `process_inbox` | Background email inbox scanning |

Celery broker: Redis (default). When Redis is unavailable, `CELERY_TASK_ALWAYS_EAGER=True`
makes tasks run synchronously in the Flask process (graceful degradation).

### Utilities

| File | Purpose |
|---|---|
| `app/utils/admin_utils.py` | `is_admin()`, `get_current_user()` helpers |
| `app/utils/logging_config.py` | JSON-structured logging setup |

### Configuration

```
backend_legacy/config/settings.py
    ├─ BaseConfig          ← shared defaults
    ├─ DevelopmentConfig   ← SQLite, DEBUG, relaxed limits, eager Celery
    ├─ TestingConfig        ← In-memory SQLite, TESTING=True
    └─ ProductionConfig     ← Strict — raises RuntimeError if secrets missing
```

Runtime config is loaded via `config[config_name]` in `create_app()`.
Secrets from `.env` files (root `.env` + `backend_legacy/.env`).

---

## Browser Extension

| Item | Detail |
|---|---|
| **Entry** | `apps/extension/manifest.json` (Manifest V3) |
| **Background** | `apps/extension/scripts/background.js` — service worker |
| **Content Scripts** | `apps/extension/scripts/content.js` |
| **Popup** | `apps/extension/popup.html` + `popup.js` |
| **API Config** | `apps/extension/scripts/config.js` — `BACKEND_URL = http://localhost:5000` (dev) |
| **Scan Flow** | Popup / content script → POST `/api/scan/url` with JWT → display result |
| **Auth** | JWT stored in `chrome.storage.local`, passed as `Authorization: Bearer` header |

---

## Infrastructure

| Service | Dev default | Production |
|---|---|---|
| **Database** | SQLite (`instance/phishing.db`) | PostgreSQL via `DATABASE_URL` |
| **Redis** | Not required (memory fallback) | Required for rate limiting + Celery |
| **Celery** | Eager mode (sync, no broker) | Redis broker |
| **ML Microservice** | Skipped (uses local pkl fallback) | Optional FastAPI at `ML_SERVICE_URL` |
| **SMTP** | SMTP mocked/skipped | Real credentials via `.env` |

---

## Error Handling

All API errors return JSON:
```json
{"error": "Human-readable message", "description": "..."}
```

Global handler in `app/__init__.py`:
- HTTP errors pass through with their status code
- Unhandled exceptions return `500` with a generic message
- Logs full traceback server-side

---

## Authentication Flow

```
1. User POST /api/auth/login  { email, password }
2. Flask AuthService → bcrypt verify → create_access_token (JWT)
3. Token returned to browser → stored in localStorage
4. All subsequent requests: Authorization: Bearer <token>
5. Flask @jwt_required() decorator validates token on every protected route
6. get_jwt_identity() returns user_id → User.query.get(user_id) resolves user
7. 401 → frontend aegis_api.js redirects to /login/index.html
```
