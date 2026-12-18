# 30 — Celery Tasks, Incident Management & Complete Services Layer

## PART 1: Celery Task Definitions
### Source: `backend_legacy/app/tasks/`

---

## scan_tasks.py — The Core Async Scan Pipeline

Two Celery tasks handle all scanning:

### Task 1: `scan_url_task` (name: `tasks.scan_url`)
```
Trigger: POST /api/scan/url (when Celery is available)
Worker: Default Celery queue
Max Retries: 2 (with 5 second delay between retries)
```

**What it does:**
1. Receives URL and user_id.
2. Calls `ScannerService.scan_url(url, user_id)`.
3. On success: records `worker_task=success` metric, returns result dict.
4. On failure: retries up to 2 times with `countdown=5`.
5. Logs structured JSON at every stage (start, complete, error).

### Task 2: `scan_email_task` (name: `tasks.scan_email`)
Identical structure to `scan_url_task` but calls `ScannerService.scan_email()`.

### Retry Logic (Important for interviews)
```python
raise self.retry(exc=exc, countdown=5)
```
If a scan crashes (e.g., network blip), Celery automatically retries it after 5 seconds, up to 2 times. If all 3 attempts fail, the task is marked as failed in Redis and the user can see the error via the polling endpoint.

---

## ml_tasks.py — ML Retraining Task
Celery task that triggers the `auto_retrain.py` pipeline on demand or via Celery Beat schedule.

## inbox_tasks.py — Email Inbox Monitoring
Background task that periodically checks a monitored email inbox for new phishing samples.

---

## PART 2: Incident Management System
### Source: `backend_legacy/app/services/incident_service.py`

The Incident system is the SOC case management module. It gives security analysts a structured workflow to track and resolve detected threats.

### Incident Lifecycle
```
Scan detects PHISHING
    ↓
Analyst creates Incident (status: "open", severity: "high")
    ↓
Incident assigned to analyst (assignee_id set)
    ↓
Analyst investigates, adds notes (incident_notes table)
    ↓
Status updated to "investigating"
    ↓
Threat resolved → status = "resolved" → status = "closed"
```

### `IncidentService` Methods
- `create_incident(scan_id, org_id, title, severity, priority)` — Creates a new incident record.
- `list_incidents(org_id, filters)` — Returns paginated incidents for an org with optional filters.
- `get_incident(incident_id, org_id)` — Fetches one incident with tenant isolation check.
- `update_incident(incident_id, org_id, data)` — Updates status, severity, or assignee.
- `add_note(incident_id, user_id, org_id, content)` — Appends investigation note.

### Tenant Isolation in Incidents
Every `IncidentService` method explicitly includes `organization_id` in all DB queries. Even if an attacker knows an `incident_id` from another organization, `get_incident(id, wrong_org_id)` will return `None` and the API will respond `404`.

---

## PART 3: Complete Services Layer Overview

| Service File | Purpose |
|---|---|
| `scanner_service.py` | Orchestrates all 4 detection engines (ML, Intel, Visual, NLP) |
| `auth_service.py` | V1 authentication — login, register, password hashing |
| `auth_service_v2.py` | V2 authentication — adds Google OAuth, API keys, repository pattern |
| `siem_service.py` | Dispatches threat webhooks to external SIEM systems |
| `incident_service.py` | SOC case management CRUD operations |
| `simulation_service.py` | Phishing simulation campaign management |
| `billing_service.py` | Razorpay subscription management |
| `inbox_service.py` | Monitored email inbox scanning |
| `notification_service.py` | Push/email alerts for detected threats |
| `cache_service.py` | Redis caching layer for VT/GSB/scan results |
| `visual_scan_service.py` | Playwright visual scanning coordination |

### `auth_service.py` vs `auth_service_v2.py` — Why Two Versions?
This is evidence of the project's evolution:
- `auth_service.py` (V1): Simple, monolithic service directly querying the User model.
- `auth_service_v2.py` (V2): Refactored using the Repository Pattern — separated data access into `UserRepository` and `ApiKeyRepository`. This makes the auth service testable and decoupled from SQLAlchemy.

This is a real architectural evolution that happened mid-development and is visible in the codebase.

---

## PART 4: Repository Pattern
### Source: `backend_legacy/app/repositories/`

The repository pattern separates database access code from business logic.

### `base_repository.py`
Abstract base class with generic CRUD operations (`get_by_id`, `get_all`, `save`, `delete`).

### `api_key_repository.py`
Extends `BaseRepository` with API-key-specific queries:
- `get_org_keys(org_id)` — All active API keys for an organization.
- Handles key hashing and prefix generation for secure programmatic access.

---

## Interview Answer
> *"The services layer was deliberately separated from the API routes. Routes handle HTTP — they parse requests and format responses. Services handle business logic — they orchestrate detection, manage incidents, and call the database. This separation means I can test the business logic independently without running an HTTP server. The Auth service even went through a refactoring from a simple V1 to a V2 that uses the Repository Pattern, which is visible as two separate files in the codebase."*
