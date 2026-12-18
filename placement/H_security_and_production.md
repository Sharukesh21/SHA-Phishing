# H. Security and Production — Hardening & Threat Modeling

---

## 1. Threat Model and Trust Boundaries

Security architecture follows the STRIDE threat modeling framework:

```
[ Untrusted Internet ]
          │ (Hostile Input: Phishing URLs, EML Attachments)
          ▼
┌────────────────────────────────────────────────────────┐
│   Trust Boundary 1: API Gateway & Input Validation     │
│   - TLS Termination, Strict CORS, Rate Limiting        │
│   - URL Grammar Validation & SSRF IP Denylist          │
└────────────────────────────────────────────────────────┘
          │
          ▼
┌────────────────────────────────────────────────────────┐
│   Trust Boundary 2: Application Execution Context      │
│   - JWT Claims Verification (RBAC & Tenant Isolation)  │
│   - Sanitized JSON Storage (Parameterized SQLAlchemy)   │
└────────────────────────────────────────────────────────┘
          │
          ▼
┌────────────────────────────────────────────────────────┐
│   Trust Boundary 3: Dynamic Analysis Sandboxes         │
│   - Isolated Headless Playwright (No Shared Cookies)   │
│   - Hard Process Timeouts (8s - 10s Kill Signals)      │
└────────────────────────────────────────────────────────┘
```

---

## 2. Input Sanitization and Output Encoding

- **URL Sanitization (`secure_http.py`)**:
  - Rejects URLs with embedded credentials (`http://user:pass@domain.com`).
  - Rejects non-HTTP schemes (`file://`, `ftp://`, `gopher://`, `data:`).
  - Normalizes percent-encoded sequences to prevent filter evasion.
- **HTML Output Encoding**:
  - All dynamic data rendered into the DOM (e.g., target URLs, email subjects) uses standard `textContent` or `innerText` setters rather than `innerHTML`.
  - Where HTML interpolation is required for evidence lists, inputs pass through an explicit `escapeHtml()` utility to convert `<`, `>`, `&`, `"`, and `'` into their corresponding HTML entities.

---

## 3. Secrets and Environment Configuration

- **Zero Hardcoded Secrets**: All production secrets (`SECRET_KEY`, `JWT_SECRET_KEY`, `VIRUSTOTAL_API_KEY`, `RAZORPAY_KEY_SECRET`) are loaded exclusively from `.env` via `python-dotenv`.
- **Strict Startup Checks (`admin_utils.py`)**:
  ```python
  ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL')
  if not ADMIN_EMAIL:
      raise ValueError("FATAL: ADMIN_EMAIL must be set in your .env file.")
  ```
  The server refuses to start if critical administrative configurations are missing.
- **Git Protection**: `.gitignore` strictly bans `.env`, `*.db`, `*.pyc`, `venv/`, and `saved_models/*.pkl` from being committed. `.gitleaks.toml` is configured to prevent accidental API key leaks.

---

## 4. Mitigation of Common Vulnerabilities (OWASP Top 10)

| Vulnerability | Attack Vector | SHA Mitigation Strategy | Exact Code Location |
| :--- | :--- | :--- | :--- |
| **SQL Injection** | Attacker injects SQL payloads via username or URL search fields. | 100% Parameterized queries via SQLAlchemy ORM. No raw SQL concatenation (`f"SELECT * FROM..."`) exists in the codebase. | `app/api/reports.py`, `app/models/` |
| **Cross-Site Scripting (XSS)** | Malicious URLs containing `<script>alert(1)</script>` rendered in the dashboard. | Eradicated `innerHTML` in frontend; enforced strict Content Security Policy (CSP); output encoding. | `frontend_legacy/assets/js/dashboard.js`, Phase 10 |
| **Server-Side Request Forgery (SSRF)** | Attacker submits `http://169.254.169.254/latest/meta-data/` to steal cloud credentials. | `safe_get()` resolves DNS before connecting, validates IP against private/loopback/link-local CIDR blocks, and aborts immediately if restricted. | `backend_legacy/app/utils/secure_http.py` |
| **Cross-Site Request Forgery (CSRF)** | Malicious third-party sites trigger unauthorized scans or profile updates. | JWT authentication stored with `SameSite=Lax` / `Strict` cookie flags; state-mutating requests require Bearer token headers. | `app/__init__.py`, `app/api/auth.py` |

---

## 5. Rate Limiting and Abuse Prevention

- **Dynamic Tiered Rate Limiting**:
  - Implemented using `Flask-Limiter` with Redis backend (falling back to memory):
  - Free tier: 10 scans per day.
  - Auth registration: 5 requests per minute (prevents automated bot signups).
  - Auth login: 10 requests per minute (mitigates brute-force credential stuffing).
  - Pro / Enterprise / Super-Admin: Uncapped ($1,000,000/\text{day}$).

---

## 6. Authentication, Roles, and Permissions (RBAC)

```mermaid
graph TD
    User([Incoming Authenticated User]) --> Check{Role Evaluation}
    Check -->|super_admin / ADMIN_EMAIL| SuperAdmin[Full Platform Control: /admin, MLOps Model Promotion, Cross-Tenant Inspection]
    Check -->|org_owner / org_admin| OrgAdmin[Tenant Control: Team Members, Billing, SIEM Webhooks, Simulations]
    Check -->|analyst| Analyst[SOC Operations: Review Scans, Update Incident States, Add Notes]
    Check -->|employee| Employee[Standard User: Submit Personal Scans, View Personal History]
```

---

## 7. Dependency Vulnerabilities and Patching

- Regular audits using Python `pip-audit` and `safety`.
- Specific version pinning in `backend_legacy/requirements.txt` (Flask 3.0.0, SQLAlchemy 3.1.1, Scikit-learn 1.6.0).
- Substituted problematic native compilation drivers (e.g., removing uncompiled psycopg2 binaries in favor of resilient pure-Python or SQLite drivers during local cross-platform operation).

---

## 8. Deployment, Health Checks, and Observability

### Health Probes (`app/api/health.py`)
- `/health/live`: Liveness probe. Returns HTTP 200 if Flask WSGI is responding.
- `/health/ready`: Readiness probe for container orchestrators (Kubernetes / Docker Compose). Tests active connection to SQLite/PostgreSQL and Redis:
  ```json
  {
    "status": "ready",
    "checks": {
      "database": "ok",
      "redis": "ok"
    }
  }
  ```
- `/health/detail`: Administrative diagnostic endpoint returning millisecond connection latencies across all backend dependencies.

### Container Orchestration (`docker-compose.yml`)
- Multi-container architecture isolating:
  - `web`: Flask backend running Gunicorn.
  - `redis`: Redis message broker.
  - `celery_worker`: Background scanning worker pool.
  - `celery_visual`: Dedicated queue for headless Playwright execution.
  - `db`: PostgreSQL 15 database container.
