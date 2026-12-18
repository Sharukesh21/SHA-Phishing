# Module Ownership Matrix

This document clarifies the single authoritative owner for every major concern in the SHA Phishing Detection System.
It specifically flags confusingly named legacy files and clarifies their true runtime responsibilities to prevent duplicate implementations.

| Responsibility | Canonical Owner | Consumers | Notes |
|---|---|---|---|
| **Configuration** | `backend_legacy/config/settings.py` | Flask App, Celery, Tests | The single source of truth for all env loading and app config. |
| **Detection Pipeline** | `backend_legacy/app/services/scanner_service.py` | API (`scanner.py`), Workers (`scan_tasks.py`) | **PROTECTED.** The core heuristic, ML, and threat-intel orchestration logic. |
| **ML Inference** | `backend_legacy/app/ml/inference/predictor.py` | `scanner_service.py`, `ml-service_legacy` | Loads `rf_url_model.pkl`. Serves as local fallback if ML microservice is unreachable. |
| **URL Features** | `backend_legacy/app/feature_extractors/url_features.py` | `scanner_service.py` | **PROTECTED.** Real-time feature extraction for ML scoring. |
| **Database** | `backend_legacy/app/models/` + `Flask-SQLAlchemy` | Services, APIs | Single SQLite (dev) / PostgreSQL (prod) connection maintained via `db` object. |
| **User Authentication** | `backend_legacy/app/services/auth_service.py` | API (`auth.py`) | Handles login, register, JWT creation, and Google OAuth. |
| **API Keys Management** | `backend_legacy/app/services/auth_service_v2.py` | API (`api_keys_controller.py`) | **DO NOT CONFUSE WITH AUTH.** This module purely handles API key generation/revocation for enterprise integrations. |
| **API Client** | `frontend_legacy/assets/js/aegis_api.js` | All frontend `.html`/`.js` files | Single centralized HTTP client configuring `_API_HOST` and injecting JWT headers. |
| **Background Tasks** | `backend_legacy/app/tasks/` (Celery) | Redis broker | Defines async scan, ML, and inbox tasks. Falls back to eager/sync mode gracefully. |
| **Dashboard Stats** | `backend_legacy/app/api/reports.py` | `frontend_legacy/dashboard/`, `frontend_legacy/admin/` | Feeds the legacy frontend UI. The duplicate `dashboard_controller.py` has been deleted. |
| **Admin Analytics** | `backend_legacy/app/api/reports.py` | `frontend_legacy/admin/` | Admin views rely on standard history/stats APIs. The unused `admin_controller.py` was deleted. |
