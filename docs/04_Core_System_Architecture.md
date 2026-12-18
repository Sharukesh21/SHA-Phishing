# 04 — Core System Architecture (Deep Dive)

## Application Factory Pattern (`app/__init__.py`)

The Flask app is created using the **Application Factory Pattern** — a `create_app()` function rather than a global `app = Flask(__name__)`. This is a production best practice.

### Why Application Factory?
- Allows creating multiple app instances with different configs (testing vs. production).
- Celery workers can import the factory and create their own app context.
- Prevents circular imports.

### What `create_app()` Does (Step by Step)
1. Creates `Flask(__name__)` instance.
2. Loads configuration from environment variables via `python-dotenv`.
3. Initializes `SQLAlchemy` ORM and runs database migrations.
4. Sets up `Flask-Bcrypt`, `Flask-JWT-Extended`, `Flask-CORS`, `Flask-Limiter`.
5. Attaches security headers to every response: `X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection`, `Strict-Transport-Security` (production only).
6. Attaches a **request correlation ID** (`X-Request-ID`) to every request using `uuid4()` — critical for tracing requests across microservices.
7. Logs slow requests (> 1000ms threshold) as warnings.
8. Configures Celery with Flask app context so all tasks have database access.
9. Initializes Prometheus metrics at `/metrics`.
10. Registers all 11 Flask Blueprints (auth, scanner, incidents, billing, etc.).
11. Registers a **global error handler** that converts ALL unhandled exceptions to JSON responses (never HTML error pages).
12. Serves the frontend `index.html` as a catch-all route.

---

## The Four-Layer Architecture

```
┌─────────────────────────────────────┐
│  Layer 1: API (Routes / Blueprints)  │
│  auth.py, scanner.py, incidents.py  │
│  Controllers: billing, api-keys...  │
└────────────────┬────────────────────┘
                 │ calls
┌────────────────▼────────────────────┐
│  Layer 2: Services (Business Logic)  │
│  scanner_service.py                 │
│  auth_service_v2.py                 │
│  incident_service.py                │
│  siem_service.py, billing_service   │
└────────────────┬────────────────────┘
                 │ uses
┌────────────────▼────────────────────┐
│  Layer 3: Repositories / Models      │
│  user.py, scan.py, incident.py      │
│  base_repository.py                 │
│  api_key_repository.py              │
└────────────────┬────────────────────┘
                 │ reads/writes
┌────────────────▼────────────────────┐
│  Layer 4: Database (PostgreSQL)      │
│  Tables: users, scans, incidents,   │
│  organizations, saas_subscriptions  │
│  inbox_integrations, siem_webhooks  │
└─────────────────────────────────────┘
```

---

## Request Lifecycle (Complete Trace)

```
1. User: POST /api/scan/url  {"url": "http://paypal-fake.xyz"}

2. Flask receives request
   → start_timer() records g.start_time
   → uuid4() generates X-Request-ID

3. @jwt_required() validates Bearer token (or skips if optional)

4. Flask-Limiter checks: has this IP exceeded rate limit?
   → If yes: 429 Too Many Requests
   → If no: continue

5. scanner.py route handler extracts URL from JSON body

6. Check if Celery/Redis is available:
   → YES: enqueue scan_url_task, return {job_id} immediately
   → NO:  call ScannerService.scan_url() synchronously

7. ScannerService.scan_url():
   a. SSRF validation (ssrf_validator.py resolves DNS, blocks private IPs)
   b. URLFeatureExtractor.extract_features(url)  → 20 features dict
   c. ThreadPoolExecutor(max_workers=4):
      - Thread 1: predictor.predict_url(features) → ML risk score
      - Thread 2: intel_manager.gather_intelligence(url)
                  → concurrent VT + GSB calls
   d. SimilarityEngine.analyze_dom(url) → DOM brand comparison
   e. Aggregate all scores into final risk_score (0–100)
   f. Determine status: safe/suspicious/phishing

8. build_url_explanation() → evidence list with human-readable signals

9. Scan record saved to PostgreSQL:
   {target, scan_type, risk_score, status, details(JSON)}

10. If risk_score > threshold: siem_service.dispatch() → SIEM webhook

11. Response returned to user:
    {scan_id, result: {status, risk_score, explanation}}

12. add_security_headers() adds X-Content-Type-Options etc.
13. after_request logs: method, path, duration_ms, status_code
```

---

## Security Headers (Verified from `__init__.py`)

Every HTTP response automatically includes:

| Header | Value | Purpose |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | Prevents MIME-type sniffing attacks |
| `X-Frame-Options` | `SAMEORIGIN` | Prevents clickjacking |
| `X-XSS-Protection` | `1; mode=block` | Browser XSS filter |
| `Strict-Transport-Security` | `max-age=31536000` | Forces HTTPS (production only) |
| `X-Request-ID` | UUID | Distributed request tracing |

---

## Rate Limiting Architecture

`Flask-Limiter` uses Redis as its storage backend (falls back to in-memory if Redis is unavailable). Limits persist across all worker processes when Redis is available — preventing distributed brute force.

If Redis ping fails during startup, the app logs a warning and falls back to `memory://` automatically — **it never crashes on Redis failure**.
