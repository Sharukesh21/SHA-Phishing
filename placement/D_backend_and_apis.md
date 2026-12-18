# D. Backend and APIs — Technical Architecture

---

## 1. Controllers, Services, Repositories, and DTOs

The backend follows an adapted Layered Architecture inside Flask:

```
[ HTTP Ingress / Flask Blueprints (Controllers) ]
                      │
                      ▼
[ Business Domain Services (Service Layer) ]
                      │
                      ▼
[ SQLAlchemy Models & Engine Adapters (Data Access / Repository) ]
                      │
                      ▼
[ DTOs / Serialization Layer (to_dict() / Marshaling) ]
```

- **Controllers (Blueprints)**: Reside in `app/api/` and `app/controllers/v1/`. Responsible only for deserializing incoming requests, verifying authentication tokens, invoking rate limits, delegating to the appropriate service, and formatting the HTTP status code and response envelope.
- **Service Layer**: Resides in `app/services/` (e.g., `scanner_service.py`, `auth_service.py`, `incident_service.py`, `billing_service.py`, `siem_service.py`). Encapsulates pure business logic, orchestration of thread pools, and external service failover rules. Controllers never make direct raw database queries or call external APIs directly.
- **Repository / Data Access Layer**: Encapsulated within the SQLAlchemy ORM models (`app/models/`). Entities manage their own table mappings, default constraints, and relationship integrity.
- **DTOs / Marshaling**: Handled explicitly via model methods (`to_dict()`, `to_public_dict()`) and dedicated serialization helpers. This prevents password hashes or sensitive OAuth tokens from being leaked in public API responses.

---

## 2. Complete REST Methods, Routes, Status Codes, and Payloads

| Route | Method | Auth Required | Request Body | Response Status | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/api/auth/register` | `POST` | None | `{"username", "email", "password"}` | `201 Created` / `400` | Creates user account & returns JWT |
| `/api/auth/login` | `POST` | None | `{"email", "password"}` | `200 OK` / `400` | Authenticates & sets JWT cookie/token |
| `/api/auth/me` | `GET` | Bearer JWT | None | `200 OK` / `401` | Returns authenticated user profile |
| `/api/scan/url` | `POST` | Optional | `{"url": "https://..."}` | `200 OK` / `202 Accepted` | Scans URL (sync or returns Celery job ID) |
| `/api/scan/email` | `POST` | Optional | `{"content": "..."}` | `200 OK` / `202 Accepted` | Scans plain-text or HTML email body |
| `/api/scan/email/eml` | `POST` | Optional | `multipart/form-data (file)` | `200 OK` / `400` | Deep cryptographic scan of `.eml` |
| `/api/scan/result/<job_id>` | `GET` | Optional | None | `200 OK` / `202 Pending` | Polls asynchronous Celery scan status |
| `/api/reports/stats` | `GET` | Bearer JWT | None | `200 OK` | Scoped platform metrics & scan counts |
| `/api/reports/history` | `GET` | Bearer JWT | None | `200 OK` | Paginated user/tenant scan history |
| `/api/reports/timeline` | `GET` | Bearer JWT | None | `200 OK` | 7-day threat trend timeline data |
| `/api/reports/csv` | `GET` | Bearer JWT | None | `200 OK (text/csv)` | Generates downloadable CSV report |
| `/api/incidents` | `GET` | Bearer JWT | None | `200 OK` / `403` | Lists tenant security incident tickets |
| `/api/incidents/<id>` | `PATCH` | Bearer JWT | `{"status", "assignee_id"}` | `200 OK` | Updates incident triage state |
| `/api/v1/billing/checkout`| `POST` | Bearer JWT | `{"tier": "pro"}` | `200 OK` / `400` | Initiates Razorpay subscription checkout |
| `/api/v1/billing/webhook` | `POST` | None (Signed) | Raw JSON payload | `200 OK` / `400` | Razorpay payment webhook listener |
| `/health/live` | `GET` | None | None | `200 OK` | Orchestrator process liveness probe |
| `/health/ready` | `GET` | None | None | `200 OK` / `503` | Verifies DB and Redis operational health |

---

## 3. Validation and Exception Handling

### Input Validation
- **JSON Parsing**: Uses `request.get_json(silent=True) or {}` to prevent unhandled 400 Bad Request tracebacks on malformed body payloads.
- **URL Syntax Checks**: `validate_url_syntax()` in `app/utils/secure_http.py` enforces RFC 3986 grammar, restricts schemes strictly to `http` and `https`, bans whitespace and embedded null bytes, and limits URL lengths to 2048 characters.
- **Payload Boundaries**: Plain-text email payloads are capped at 50,000 characters; raw `.eml` uploads are capped at 500KB to protect against buffer exhaustion or denial-of-service (ReDoS) attacks.

### Global Exception Handling (`app/__init__.py`)
A unified error handler intercepts all uncaught exceptions across the application:
```python
@app.errorhandler(Exception)
def handle_exception(e):
    if isinstance(e, HTTPException):
        return jsonify(error=e.name, description=e.description), e.code
    app.logger.error(f"Unhandled Exception: {e}", exc_info=True)
    return jsonify(error="Internal Server Error", description=str(e)), 500
```
This guarantees that clients **never receive HTML stack traces or raw server tracebacks** that could leak filesystem internals or database queries.

---

## 4. Authentication versus Authorization

```mermaid
flowchart LR
    A[Client Request] --> B{Authentication: Who are you?}
    B -->|Invalid Token| C[HTTP 401 Unauthorized]
    B -->|Valid JWT| D{Authorization: What can you do?}
    D -->|Non-Admin accesses /admin| E[HTTP 403 Forbidden]
    D -->|Free tier accesses /enterprise| E
    D -->|Permitted| F[Resource Returned / Executed]
```

### Authentication Layer
- Handled by `Flask-JWT-Extended` using HS256 symmetric signing backed by `JWT_SECRET_KEY`.
- **Dual-Mode Dispatch**: Supports both standard HTTP `Authorization: Bearer <token>` headers (used by the Chrome Extension, API clients, and AJAX calls) and `set_access_cookies()` HTTP-only cookies for web browser sessions.
- Optional authentication on `/api/scan/url` allows public/anonymous trial scans while binding authenticated user scans directly to `user_id` and `organization_id`.

### Authorization Layer (RBAC & Multi-Tenancy)
- Managed by `app/utils/admin_utils.py` and service-level filters:
  - **Super-Admin**: Bound exclusively to the email matching `ADMIN_EMAIL` in `.env` (default `test@aegis.com`). Super-admin bypasses tenant boundaries and accesses `/admin/index.html` and model registry promotion.
  - **Tenant Scoping**: All queries for scans, incidents, and API keys are automatically filtered by `organization_id`. Analysts and org-admins can only read and mutate data belonging to their company.
  - **Feature Gates**: The enterprise controller enforces tier-based access:
    ```python
    paid_tiers = ('pro', 'enterprise')
    if user.tier not in paid_tiers:
        return jsonify({"error": "Enterprise features require Pro or Enterprise plan."}), 403
    ```

---

## 5. Middleware, Filters, and Dependency Injection

- **`before_request` Hook**:
  - Initializes request duration timing via `g.start_time = time.time()`.
  - Extracts or generates a distributed correlation ID (`X-Request-ID` or `uuid.uuid4()`) and binds it to `g.request_id` for end-to-end request tracing.
- **`after_request` Hook**:
  - Automatically calculates request execution latency.
  - Injects OWASP recommended security headers on all responses:
    - `X-Content-Type-Options: nosniff`
    - `X-Frame-Options: SAMEORIGIN`
    - `X-XSS-Protection: 1; mode=block`
    - `Strict-Transport-Security: max-age=31536000; includeSubDomains` (production)
  - Logs slow requests exceeding `SLOW_REQUEST_THRESHOLD_MS` (1000ms) with full structured context.
- **Flask-Limiter**: Injects dynamic per-user rate limiting using Redis storage (falling back to memory) based on user tier.

---

## 6. Transactions and Concurrency

- **Session Lifecycle**: Handled via Flask-SQLAlchemy scoped sessions. Each request operates within its own session context; commits are explicitly executed upon successful operation (`db.session.commit()`).
- **Failure Rollbacks**: Unhandled service exceptions trigger automatic rollbacks via SQLAlchemy to preserve data integrity and prevent partial records from being committed.
- **Concurrency Model**:
  - **WSGI Concurrency**: Gunicorn spawns multiple worker processes (pre-fork model).
  - **Thread-Level Concurrency**: `ScannerService` dispatches 5 concurrent futures inside a bounded `ThreadPoolExecutor(max_workers=5)`.
  - **Task Queue Concurrency**: Celery distributed workers pull compute-heavy scans off Redis queues, completely isolating long-running browser executions from the HTTP worker thread pool.
  - **Critical Thread Safety**: Playwright and database connections are instantiated per-thread; no shared mutable state exists across worker threads.

---

## 7. Structured JSON Logging and Observability

- **Structured Logging (`logging_config.py`)**: Uses `python-json-logger` to output machine-readable JSON logs to `stdout`:
  ```json
  {
    "timestamp": "2026-10-12T06:22:17Z",
    "level": "INFO",
    "logger": "app.api.scanner",
    "event": "scan_request",
    "scan_type": "url",
    "user_id": 1,
    "request_id": "8fa1-4a12-b921",
    "duration_ms": 342.1
  }
  ```
- **Prometheus Metrics**:
  - Exported on `/metrics` via `prometheus-flask-exporter`.
  - Exposes operational counters:
    - `SHA_SCANS_TOTAL`: Labeled by `scan_type`, `status`, `ml_source`.
    - `SHA_SCAN_DURATION`: Histogram tracking end-to-end scan latency.
    - `SHA_SCAN_FAILURES`: Labeled by `scan_type` and `error_type`.

---

## 8. API Testing and Integration Testing

- Tests are automated using `pytest` inside the `tests/` directory:
  - `tests/test_api.py`: Comprehensive integration tests covering:
    - User registration, login, and bad password handling.
    - JWT token validation and route protection.
    - URL scanner input validation (missing URL, invalid protocol).
    - Rate limiter verification.
    - Reports stats, history, and CSV generation.
- **Testing Configuration**: Runs against an isolated in-memory SQLite database (`create_app('testing')`) where `db.create_all()` and `db.drop_all()` run before and after every test fixture, ensuring total isolation and zero state pollution across test runs.
