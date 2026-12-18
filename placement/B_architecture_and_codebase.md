# B. Architecture and Codebase — SHA Phishing Detection Platform

---

## 1. Complete System Architecture Diagram

```mermaid
flowchart TD
    subgraph Clients [Client Layer]
        A1[Web Browser - Single Page UI]
        A2[Chrome Browser Extension v5.0]
        A3[External SIEM / API Client]
    end

    subgraph Ingress [Ingress & Gateway]
        B1[Gunicorn / Flask Server :5000]
        B2[Flask-CORS / Security Headers Middleware]
        B3[Flask-Limiter Rate Limiter]
        B4[Flask-JWT-Extended Dual-Auth Manager]
    end

    subgraph BackendCore [Flask Core Engine - backend_legacy/app]
        C1[API Blueprints: /auth, /scan, /reports, /incidents, /v1/enterprise]
        C2[Scanner Service & Orchestrator]
        C3[Async Task Dispatcher]
    end

    subgraph Workers [Async Queue & Background Workers]
        D1[Redis Message Broker :6379]
        D2[Celery Worker Cluster: default queue]
        D3[Celery Worker: sha.visual dedicated queue]
    end

    subgraph AnalysisEngines [Multi-Engine Detection Pipeline]
        E1[FastAPI ML Microservice :8000]
        E2[Local Random Forest Model + URL Feature Extractor]
        E3[Threat Intel Manager: VirusTotal & GSB]
        E4[DOM Similarity Engine: BeautifulSoup & Difflib]
        E5[Visual Spoofing Service: Headless Playwright]
        E6[JS Dynamic Sandbox: AST & Runtime Obfuscation Detector]
        E7[Email NLP & RFC822 Header Validator: SPF/DKIM/DMARC]
    end

    subgraph Storage [Data & Model Persistence]
        F1[(PostgreSQL / SQLite Database)]
        F2[(Redis Cache: 24h Threat Intel, Rate Limits, Job State)]
        F3[ml_registry.json + rf_url_model.pkl]
    end

    A1 -->|REST / JWT Cookies| B1
    A2 -->|REST / Bearer JWT| B1
    A3 -->|X-API-Key / Bearer| B1
    B1 --> B2 --> B3 --> B4 --> C1
    C1 --> C2
    C2 -.->|If Redis Up: Async Job| D1 --> D2
    D2 --> D3
    C2 -->|Concurrent ThreadPoolExecutor| AnalysisEngines
    D2 -->|Async Worker Task| AnalysisEngines
    AnalysisEngines <--> F1
    AnalysisEngines <--> F2
    E2 <--> F3
    C1 --> F1
```

---

## 2. Frontend, Backend, Database, and External Services

| Layer | Technologies / Packages | Responsibility in Project |
| :--- | :--- | :--- |
| **Frontend** | HTML5, TailwindCSS (Dark Cyber theme), Chart.js, GSAP 3.12, FontAwesome 6.4, Vanilla JS (`aegis_api.js`, `guard.js`, `dashboard.js`). | Renders real-time telemetry, animated threat scores, interactive DOM explainability cards, live scan feeds, and enterprise administrative controls. Direct file-protocol and web-server agnostic. |
| **Backend** | Python 3.11+, Flask 3.0, SQLAlchemy 3.1, Celery 5.3, Gunicorn 21.2, Flask-JWT-Extended, Flask-Limiter, Flask-Bcrypt. | Core application logic, routing, request validation, authentication, multi-tenant isolation, concurrent scanning execution, incident automation, and metric reporting. |
| **ML Engine** | Scikit-learn 1.6, Pandas 2.2, NumPy 2.0, Joblib 1.4, FastAPI microservice (`ml-service_legacy/`), Python `tldextract`. | Feature vector transformation, Random Forest probabilistic inference, SHA-256 model verification, and MLOps registry tracking. |
| **Database** | SQLite (`phishing.db`) in development; PostgreSQL (`psycopg2`) in production. Managed by Flask-Migrate (Alembic). | Relational store for users, tenants, scans, security incidents, API keys, audit logs, notifications, and simulation campaigns. |
| **Cache & Queue** | Redis 5.0+, Memory fallback (`memory://`). | Stores async task IDs, rate limiting counters, threat intelligence cache (24h TTL), and session metadata. |
| **External Services** | VirusTotal v3 API, Google Safe Browsing v4 API, Razorpay Payment Gateway, O365 Graph / Google Workspace OAuth2. | Live reputation checking, enterprise subscription billing, and enterprise mailbox security inspection. |

---

## 3. Folder and File Structure and Each Module's Purpose

```
c:\Users\kesh5\Downloads\projects\phishing
├── backend_legacy/                  # Core Flask Application & API Service
│   ├── app/
│   │   ├── __init__.py              # Application factory (create_app), extension wiring, security headers, SPA router
│   │   ├── api/                     # REST API controllers
│   │   │   ├── auth.py              # User registration, login, JWT token issue, profile management
│   │   │   ├── scanner.py           # /api/scan/url and /api/scan/email entrypoints; sync/async routing
│   │   │   ├── reports.py           # Stats, timeline history, CSV export, operational metrics
│   │   │   ├── incidents.py         # SOC incident management, notes, triage state transitions
│   │   │   ├── extension.py         # Browser extension allowlists and sync endpoints
│   │   │   ├── ml_ops.py            # Model registry querying, promotion, rollback, and feature importance
│   │   │   └── health.py            # /health/live, /health/ready, /health/detail probes
│   │   ├── controllers/v1/          # Enterprise v1 controllers (Billing, SIEM, Organizations, API keys)
│   │   ├── feature_extractors/      # Lexical extraction logic (url_features.py, email_features.py)
│   │   ├── ml/                      # Model storage and local inference
│   │   │   ├── ml_registry.json     # Active model metadata, SHA-256 integrity hash, expected feature list
│   │   │   ├── saved_models/        # Pickled models (rf_url_model.pkl)
│   │   │   └── inference/predictor.py # PhishingPredictor singleton with integrity verification & heuristic fallback
│   │   ├── models/                  # SQLAlchemy Relational Models (User, Scan, Organization, Incident, etc.)
│   │   ├── sandbox/                 # Headless JS runtime analysis (js_sandbox.py)
│   │   ├── services/                # Business services (scanner_service.py, auth_service.py, etc.)
│   │   ├── similarity_engine/       # DOM template matching (dom_similarity.py)
│   │   ├── tasks/                   # Celery asynchronous background tasks (scan_tasks.py)
│   │   ├── threat_intelligence/     # VirusTotal, Google Safe Browsing adapters with caching
│   │   └── utils/                   # Explainability, metrics, logging, secure HTTP (SSRF guard)
│   ├── config/settings.py           # Development, Testing, Production environment configs
│   ├── requirements.txt             # Backend Python dependencies
│   ├── run.py                       # Local debug entrypoint (port 5000)
│   └── seed_admin.py                # Admin user initialization script
├── frontend_legacy/                 # Production-served HTML5 / Vanilla JS UI
│   ├── index.html                   # Main entry landing page
│   ├── admin/index.html             # System Administrator health & platform statistics dashboard
│   ├── dashboard/index.html         # SOC Analyst Command Center (live URL scanning, timeline, donut chart)
│   ├── email/index.html             # Deep Email & EML analyzer interface
│   ├── history/index.html           # Full historical scan logs with risk filtering and CSV download
│   ├── reports/index.html           # PDF/CSV compliance report generation view
│   ├── enterprise/index.html        # Enterprise Hub (Simulations, Mailbox Integrations, SIEM Webhooks)
│   ├── billing/index.html           # Tier upgrade & Razorpay checkout integration
│   ├── settings/index.html          # Profile settings, API Key management, and password update
│   ├── login/index.html             # Sign in with JWT issuance
│   ├── register/index.html          # New organization / user onboarding
│   └── assets/                      # CSS styling, brand logos, client-side JS libraries
├── ml-service_legacy/               # Standalone FastAPI ML Microservice (port 8000)
│   ├── main.py                      # FastAPI app entrypoint
│   ├── core/predictor.py            # Microservice prediction pipeline
│   └── mlops/pipeline.py            # Automated training and retrain scheduling
├── models/                          # Root model artifacts and version manifests
├── report/                          # Engineering milestone audit reports (Phase 1 to Phase 10)
├── tests/                           # Pytest automated test suite (test_api.py, test_stack.py)
├── docker-compose.yml               # Multi-container orchestration (Flask, Redis, Celery, Postgres)
├── .env.example                     # Environment template specifying all required secrets
└── start_aegis.bat                  # One-click Windows development orchestrator
```

---

## 4. Application Startup Sequence

```mermaid
sequenceDiagram
    autonumber
    participant Shell as start_aegis.bat / run.py
    participant AppFactory as app.create_app()
    participant DB as SQLAlchemy / SQLite
    participant Redis as Redis Server
    participant Celery as Celery Broker
    participant Predictor as PhishingPredictor Singleton

    Shell->>AppFactory: Invokes create_app('development')
    AppFactory->>AppFactory: Loads config/settings.py & checks ADMIN_EMAIL in .env
    AppFactory->>DB: db.init_app(app) & migrate.init_app(app)
    AppFactory->>Redis: Pings REDIS_URL (timeout=1.0s)
    alt Redis is Available
        AppFactory->>Celery: Configures Celery broker URL & result backend
    else Redis is Offline
        AppFactory->>AppFactory: Downgrades Celery to eager/sync mode & Limiter to memory://
    end
    AppFactory->>Predictor: Instantiates PhishingPredictor singleton
    Predictor->>Predictor: Reads ml_registry.json & verifies rf_url_model.pkl SHA-256 checksum
    alt Hash Matches
        Predictor->>Predictor: Loads .pkl into memory via joblib
    else Hash Mismatch or Missing File
        Predictor->>Predictor: Emits warning and activates calibrated heuristic fallback
    end
    AppFactory->>AppFactory: Registers Blueprints (/auth, /scan, /reports, /incidents, /v1)
    AppFactory->>AppFactory: Mounts SPA fallback router (serves frontend_legacy/)
    Shell->>Shell: Binds Flask WSGI server to http://0.0.0.0:5000
```

---

## 5. Request Lifecycle from Input to Final Output

Trace of a user submitting `https://suspicious-login.com` via the Command Center:

```mermaid
sequenceDiagram
    autonumber
    participant UI as Dashboard UI (dashboard.js)
    participant API as Flask API (/api/scan/url)
    participant SEC as Secure HTTP (validate_url_syntax)
    participant Celery as Redis / Celery Task Queue
    participant Scanner as ScannerService.scan_url()
    participant TPool as ThreadPoolExecutor (5 Workers)
    participant Engines as ML / Intel / Sim / Visual / JS
    participant DB as Relational Database
    participant SOC as Incident / SIEM Dispatcher

    UI->>API: POST /api/scan/url { "url": "..." } with Authorization: Bearer <JWT>
    API->>API: Evaluates JWT & Rate Limiter (Flask-Limiter)
    API->>SEC: validate_url_syntax(url) -> checks scheme, length, port, RFC grammar
    alt Celery is Active
        API->>Celery: scan_url_task.delay(url, user_id)
        API-->>UI: HTTP 202 Accepted { "job_id": "c1f7-..." }
        loop Polling every 1.5s
            UI->>API: GET /api/scan/result/<job_id>
        end
    else Celery Unavailable (Sync Fallback)
        API->>Scanner: ScannerService.scan_url(url, user_id)
    end

    Scanner->>TPool: Launches 5 concurrent futures (ML, Intel, Sim, Visual, JS Sandbox)
    par Concurrent Execution (Global Deadline: 10s)
        TPool->>Engines: Future 1: FastAPI Microservice :8000 (or local .pkl)
        TPool->>Engines: Future 2: ThreatIntelManager (VirusTotal + Google Safe Browsing)
        TPool->>Engines: Future 3: SimilarityEngine (DOM soup & title/input ratio)
        TPool->>Engines: Future 4: VisualScanService (Playwright screenshot comparison)
        TPool->>Engines: Future 5: JSSandbox (Headless JS execution & obfuscation scoring)
    end
    TPool-->>Scanner: as_completed() aggregates scores before timeout
    Scanner->>Scanner: Computes Combined Risk Score (0 - 100) & Status (safe/suspicious/phishing)
    Scanner->>Scanner: build_url_explanation() constructs Explainable AI evidence list
    Scanner->>DB: Commits Scan record to 'scans' table
    alt Status is Suspicious or Phishing
        Scanner->>SOC: IncidentService.create_incident_from_scan(scan_id)
        Scanner->>SOC: SiemService.dispatch_event(org_id, 'scan.phishing', payload)
    end
    Scanner-->>UI: HTTP 200 OK { scan_id, risk_score, status, confidence, explanation, visual_scan }
    UI->>UI: Renders animated GSAP risk counter, badge colors, and evidence cards
```

---

## 6. Module Dependencies and Communication

- **Internal Packaging**: The backend operates strictly via relative package imports within `backend_legacy/app`. It has **zero hard imports** to `ml-service_legacy/` or `apps/web/`.
- **FastAPI ML Service Communication**: Done exclusively via standard decoupled HTTP REST calls (`requests.Session`) to `http://localhost:8000/predict/url`. If the connection times out (300ms connect timeout), Flask drops immediately to its internal `joblib` model.
- **Microservice to Worker Decoupling**: Frontend never communicates with Redis or Celery directly; it interacts solely with Flask REST endpoints.

---

## 7. Configuration and Environment Variables

Configuration is driven by `.env` (managed by `python-dotenv` and `config/settings.py`):

| Variable | Required? | Default / Example | Purpose |
| :--- | :--- | :--- | :--- |
| `SECRET_KEY` | **Yes** | `32-byte hex string` | Signs Flask session cookies and CSRF tokens. |
| `JWT_SECRET_KEY` | **Yes** | `32-byte hex string` | Signs symmetric HS256 authentication tokens. |
| `ADMIN_EMAIL` | **Yes** | `test@aegis.com` | Declares the permanent super-admin identity. Evaluated dynamically. |
| `DATABASE_URL` | **Yes** | `sqlite:///phishing.db` | Connection string (`sqlite:///...` or `postgresql://...`). |
| `REDIS_URL` | Optional | `redis://localhost:6379/0` | Celery message broker and persistent rate-limiting store. |
| `VIRUSTOTAL_API_KEY` | Optional | `your_vt_key` | External reputation lookups. If missing, module auto-skips with 0 risk. |
| `GOOGLE_SAFE_BROWSING_API_KEY` | Optional | `your_gsb_key` | Google Safe Browsing v4 API. Auto-skips if unset. |
| `ML_SERVICE_URL` | Optional | `http://localhost:8000` | Address of external FastAPI ML microservice. |
| `RAZORPAY_KEY_ID` | Optional | `rzp_test_...` | SaaS subscription checkout public key. |
| `RAZORPAY_KEY_SECRET` | Optional | `secret...` | SaaS subscription checkout private webhook secret. |

---

## 8. Why You Selected the Architecture and Technology Stack

1. **Flask vs Django**:
   - Django is monolithic and carries heavy ORM/admin overhead unnecessary for high-speed API triage.
   - Flask's lightweight WSGI application factory allows total control over custom thread pools (`ThreadPoolExecutor`), custom middleware, and seamless embedded static file serving (`frontend_legacy/`).
2. **Celery + Redis Asynchronous Task Processing**:
   - Deep browser-based visual analysis (Playwright Chromium) takes 3–8 seconds. Running this on the main HTTP thread would exhaust Gunicorn worker threads within seconds under load. Offloading tasks to Celery maintains sub-100ms API response times for clients polling async jobs.
3. **Vanilla JS + Tailwind over Heavy Frontend Frameworks (React/Angular)**:
   - Eliminates complex client-side build steps (`node_modules`, npm vulnerabilities, Vite compilation). The entire frontend can be served directly from Flask's static handler or opened via `file://` protocol during local network containment or air-gapped lab testing.
4. **Scikit-Learn Random Forest over Deep Learning (BERT/CNN) for URLs**:
   - Random Forest classifiers on structured lexical tabular features execute inference in **under 2 milliseconds** with CPU utilization near zero. Deep transformer models require GPUs, have 500MB+ memory footprints, and add 200ms+ latency without significant accuracy gains on raw URL strings.
