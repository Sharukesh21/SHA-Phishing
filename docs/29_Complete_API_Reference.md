# 29 — Complete API Endpoints Reference

## Overview
Every API endpoint in the system verified from actual source files in `backend_legacy/app/api/` and `backend_legacy/app/controllers/v1/`.

---

## Authentication Endpoints (`api/auth.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | No | Create new user account |
| POST | `/api/auth/login` | No | Login with email/password, returns JWT |
| POST | `/api/auth/logout` | Yes (JWT) | Invalidate current token |
| POST | `/api/auth/refresh` | Yes (Refresh Token) | Get new access token |
| GET | `/api/auth/me` | Yes (JWT) | Get current user profile |
| POST | `/api/auth/google` | No | Login/register via Google OAuth |

---

## Scanner Endpoints (`api/scanner.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| POST | `/api/scan/url` | Optional | Scan a URL for phishing |
| POST | `/api/scan/email` | Optional | Scan email content as plain text |
| POST | `/api/scan/email/eml` | Optional | Upload raw `.eml` file for analysis |
| GET | `/api/scan/result/<job_id>` | Optional | Poll result of async scan by job ID |
| GET | `/api/scan/history` | Yes (JWT) | Get user's or org's scan history |

### Scan Response Example
```json
{
  "scan_id": 42,
  "result": {
    "status": "phishing",
    "risk_score": 87.5,
    "explanation": {
      "summary": "The URL was classified as PHISHING.",
      "evidence": [
        {
          "category": "URL_STRUCTURE",
          "signal": "ip_hostname",
          "description": "The URL uses an IP address.",
          "severity": "HIGH",
          "source": "feature_extractor"
        }
      ],
      "model_confidence": 92.0
    }
  }
}
```

---

## Incident Management Endpoints (`api/incidents.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| GET | `/api/incidents` | Yes (JWT, org member) | List incidents with filters |
| POST | `/api/incidents` | Yes (JWT, org member) | Create new incident |
| GET | `/api/incidents/<id>` | Yes (JWT, org member) | Get incident details + notes |
| PUT | `/api/incidents/<id>` | Yes (JWT, org member) | Update status/severity/assignee |
| POST | `/api/incidents/<id>/notes` | Yes (JWT, org member) | Add investigation note |

### Filtering Parameters (GET /api/incidents)
- `?status=open` — Filter by status
- `?severity=critical` — Filter by severity
- `?assignee_id=me` — Show only my incidents
- `?assignee_id=unassigned` — Show unassigned incidents
- `?page=1&per_page=50` — Pagination

---

## Analyst Feedback Endpoints (`api/feedback.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| POST | `/api/feedback/false-positive` | Yes (analyst/admin) | Mark scan as wrongly flagged |
| POST | `/api/feedback/confirm-threat` | Yes (analyst/admin) | Confirm scan was correctly caught |
| GET | `/api/feedback/stats` | Yes (analyst/admin) | View feedback statistics |

---

## API Key Management (`controllers/v1/api_keys_controller.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| GET | `/v1/api-keys/` | Yes (JWT, org_admin+) | List all org API keys |
| POST | `/v1/api-keys/` | Yes (JWT, org_admin+) | Create new programmatic API key |
| DELETE | `/v1/api-keys/<id>` | Yes (JWT, org_owner) | Revoke an API key |

---

## Enterprise Controller (`controllers/v1/enterprise_controller.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| GET | `/v1/enterprise/org` | Yes (JWT, org_admin+) | Get organization details |
| PUT | `/v1/enterprise/org` | Yes (JWT, org_owner) | Update org settings |
| GET | `/v1/enterprise/users` | Yes (JWT, org_admin+) | List org members |
| PUT | `/v1/enterprise/users/<id>/role` | Yes (JWT, org_owner) | Change user role |

---

## Billing Controller (`controllers/v1/billing_controller.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| GET | `/v1/billing/plan` | Yes (JWT) | Get current subscription details |
| POST | `/v1/billing/subscribe` | Yes (JWT, org_owner) | Create Razorpay subscription |
| POST | `/v1/billing/cancel` | Yes (JWT, org_owner) | Cancel subscription |

---

## Health & Monitoring (`api/health.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| GET | `/health` | No | Application health check (DB, Redis) |
| GET | `/metrics` | No | Prometheus metrics endpoint |

---

## ML Ops Endpoints (`api/ml_ops.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| GET | `/api/mlops/model/status` | Yes (admin) | Get current model info and accuracy |
| POST | `/api/mlops/retrain` | Yes (admin) | Manually trigger model retraining |

---

## Browser Extension API (`api/extension.py`)

| Method | Endpoint | Auth Required | Purpose |
|---|---|---|---|
| POST | `/api/extension/scan` | Optional | Lightweight scan endpoint for the Chrome extension |
| GET | `/api/extension/allowlist` | Yes (JWT) | Get user's personal URL allowlist |
| POST | `/api/extension/allowlist` | Yes (JWT) | Add URL to personal allowlist |
