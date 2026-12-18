# 06 — Backend Implementation (Complete Deep Dive)

## Entry Point

The application starts with `gunicorn` in production:
```bash
gunicorn "app:create_app()" --workers 4 --bind 0.0.0.0:5000
```

In development: `flask run` using the built-in server.

---

## Flask Blueprint Registration (Verified from `__init__.py`)

All 11 route modules are registered as Blueprints with their URL prefixes:

| Blueprint | URL Prefix | Source File |
|---|---|---|
| `auth_bp` | `/api/auth` | `api/auth.py` |
| `scanner_bp` | `/api/scan` | `api/scanner.py` |
| `reports_bp` | `/api/reports` | `api/reports.py` |
| `extension_bp` | `/api/extension` | `api/extension.py` |
| `incidents_bp` | `/api/incidents` | `api/incidents.py` |
| `api_keys_bp` | `/api/v1/api-keys` | `controllers/v1/api_keys_controller.py` |
| `notifications_bp` | `/api/v1/notifications` | `controllers/v1/notifications_controller.py` |
| `billing_bp` | `/api/v1/billing` | `controllers/v1/billing_controller.py` |
| `enterprise_bp` | `/api/v1/enterprise` | `controllers/v1/enterprise_controller.py` |
| `mlops_bp` | `/api/ml` | `api/ml_ops.py` |
| `health_bp` | `/health` | `api/health.py` |

---

## Scanner Service — The Core Orchestrator

`scanner_service.py` is the most important file in the backend. It coordinates all 4 detection engines.

### URL Scan Flow (Detailed)
```python
def scan_url(url, user_id):
    # Step 1: SSRF safety check
    safe_get(url)  # Raises SSRFBlockedError if internal IP

    # Step 2: Feature extraction
    features = URLFeatureExtractor.extract_features(url)

    # Step 3: Concurrent execution (ThreadPool)
    with ThreadPoolExecutor(max_workers=4) as executor:
        ml_future    = executor.submit(predictor.predict_url, features)
        intel_future = executor.submit(intel_manager.gather_intelligence, url)
        dom_future   = executor.submit(SimilarityEngine.analyze_dom, url)

    ml_score, ml_version, ml_source = ml_future.result()
    intel_result = intel_future.result()
    dom_result   = dom_future.result()

    # Step 4: Risk aggregation
    risk_score = ml_score
    risk_score += intel_result.get('total_risk_modifier', 0)
    if dom_result.get('similarity_score', 0) > 50:
        risk_score += 30  # Brand impersonation penalty
    risk_score = min(risk_score, 100.0)

    # Step 5: Status classification
    if risk_score >= 70:   status = 'phishing'
    elif risk_score >= 35: status = 'suspicious'
    else:                  status = 'safe'

    # Step 6: Explainability
    explanation = build_url_explanation(status, risk_score, ml_result, features, intel_result)

    # Step 7: Persist to PostgreSQL
    scan = Scan(target=url, scan_type='url', risk_score=risk_score,
                status=status, details={...}, user_id=user_id)
    db.session.add(scan)
    db.session.commit()

    # Step 8: SIEM dispatch (if high risk)
    if risk_score >= 70:
        siem_service.dispatch(scan)

    return result_dict, 200
```

---

## Celery Configuration (Verified from `__init__.py`)

```python
celery_app.config_from_object({
    'broker_url':         REDIS_URL,
    'result_backend':     REDIS_URL,
    'task_serializer':    'json',
    'result_serializer':  'json',
    'accept_content':     ['json'],
    'task_track_started': True,
    'task_always_eager':  False,  # True only in testing
})
```

### `ContextTask` — Critical Design
Every Celery task runs inside a `with app.app_context()` block. This gives the task access to SQLAlchemy, configuration, and all Flask extensions. Without this, Celery tasks would have no database access.

```python
class ContextTask(celery_app.Task):
    def __call__(self, *args, **kwargs):
        with app.app_context():
            return self.run(*args, **kwargs)
```

---

## Global Error Handler (Verified from `__init__.py`)

```python
@app.errorhandler(Exception)
def handle_exception(e):
    if isinstance(e, HTTPException):
        return jsonify(error=e.name, description=e.description), e.code
    app.logger.error(f"Unhandled Exception: {e}", exc_info=True)
    return jsonify(error="Internal Server Error", description=str(e)), 500
```

**Why this matters:** Without this, Flask would return an HTML error page on unhandled exceptions. APIs must always return JSON. This handler guarantees JSON regardless of error type.

---

## SocketIO Integration

The app also initializes Flask-SocketIO for real-time dashboard updates:
```python
socketio.init_app(app, message_queue=redis_url)
```

When Redis is available, SocketIO uses it as a message queue so real-time events broadcast across all gunicorn workers — not just the worker that processed the request.

---

## Slow Request Detection (Verified from `__init__.py`)

Every request automatically measures its duration. If a request takes longer than `SLOW_REQUEST_THRESHOLD_MS` (default: 1000ms), a **warning** is logged instead of an info log. This helps identify performance bottlenecks without any extra code in the route handlers.
