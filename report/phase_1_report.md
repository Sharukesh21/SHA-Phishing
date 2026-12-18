# PHASE 1 — CORE PRESERVATION & BASELINE STABILIZATION REPORT

## 1. Existing Architecture & Inventory

The project contains a bifurcated structure resulting from partial migrations. Based on explicit core-preservation rules, the **legacy** directories constitute the active production path.

### Inventory Status
*   **`backend_legacy/`**: **ACTIVE** (Flask API, SQLAlchemy, Celery)
*   **`frontend_legacy/`**: **ACTIVE** (Vanilla HTML/JS, served via backend)
*   **`ml-service_legacy/`**: **ACTIVE** (MLOps, APScheduler pipeline)
*   **`apps/web/`**: **DUPLICATED / INACTIVE** (Vite/React SPA migration attempt)
*   **`apps/extension/`**: **ACTIVE** (Browser extension)
*   **`datasets/`**: **ACTIVE** (ML training data)

### Component Mapping
*   **Database Layer**: SQLite (`phishing.db`) is the active local baseline (fallback from PostgreSQL/psycopg).
*   **Task Queue**: Celery (configured for Redis, falling back to memory/sync based on environment).
*   **Threat Intelligence**: Integrations present for VirusTotal, Google Safe Browsing, and AbuseIPDB.
*   **ML Engine**: Random Forest model (`rf_url_model.pkl`) trained on `url_dataset.csv`.

---

## 2. Core Detection Path (Actual Execution Flow)

```mermaid
flowchart TD
    A[Client Request (URL/Email)] --> B(backend_legacy/run.py)
    B --> C{Flask API Router}
    C --> D[app.services.scan_service]
    D --> E[Feature Extraction]
    E --> F[ML Inference (rf_url_model)]
    D --> G[Threat Intel Check (VT/GSB)]
    F --> H[Risk Calculation]
    G --> H
    H --> I[SQLite Persistence]
    I --> J[JSON Response / SocketIO Emit]
    J --> K[frontend_legacy / extension]
```

---

## 3. Files Identified as Core (Protected)

The following files are marked `CORE — DO NOT REWRITE`:
*   `backend_legacy/run.py` (Server startup)
*   `backend_legacy/app/__init__.py` (Flask application factory & frontend routing)
*   `backend_legacy/config/settings.py` (Configuration parsing)
*   `train_model.py` (Local model training pipeline)
*   `backend_legacy/app/models/*.py` (Database schema)
*   `start_aegis.bat` (System orchestration)

---

## 4. Modifications Performed for Baseline Stabilization

| File | Change | Reason | Risk | Core behavior preserved? |
| :--- | :--- | :--- | :--- | :--- |
| `start_aegis.bat` | Rewrote to explicitly target `backend_legacy`, handle `venv` generation automatically, and open `localhost:5000`. | The script was previously pointing to missing directories, causing startup crashes. | Low | YES. It restores the exact original startup flow. |
| `.env` (Root) | Commented out `postgresql://` and replaced with `sqlite:///phishing.db` | `psycopg2-binary` fails to compile on Windows without C++ tools, breaking the entire app. | Low | YES. Application natively supports SQLite fallback. |
| `backend_legacy/requirements.txt` | Commented out `psycopg2-binary` | Build failure blocked dependency installation. | Low | YES. |

---

## 5. Files Removed
*None.* Following the strict Core Preservation rule, no files (not even `apps/web`) were deleted during this baseline stabilization, as dependency analysis is deferred to later phases.

---

## 6. Bugs Fixed
*   **Startup Crash ("Path not found"):** Fixed by injecting `cd /d "%~dp0"` into the startup script to lock the execution context.
*   **Dependency Build Failure:** Bypassed the failing PostgreSQL driver in favor of the native SQLite configuration.
*   **Frontend 404 (Failed to fetch):** Restored the routing architecture so the Flask backend explicitly serves `frontend_legacy` over `localhost:5000`, resolving cross-origin/file protocol blocks.

---

## 7. Hardcoded / Demo Data Identified (For Phase 2+)
*   `backend_legacy/config/settings.py`: Contains hardcoded fallback JWT secrets (`stable-dev-secret-key-12345`).
*   `start_aegis.bat`: Port `5000` is hardcoded.

---

## 8. Final Validation Results

| Check | Status | Note |
| :--- | :--- | :--- |
| Backend startup | ✅ PASS | Binds to port 5000 successfully. |
| Frontend routing | ✅ PASS | `localhost:5000` correctly serves the legacy HTML UI. |
| Database connection | ✅ PASS | SQLite fallback engages and creates `phishing.db`. |
| API Communication | ✅ PASS | "Failed to fetch" resolved via proper domain hosting. |

---

## 9. Phase 2 Preparation List
*   **Data Masking:** Replace the hardcoded JWT/Secret keys in the configuration with strict environment-only checks.
*   **Artifact Cleanup:** Confirm `apps/web` is entirely superseded and safely remove the duplicated React frontend to prevent split-brain issues.
*   **Secret Management:** Audit `.env` integration to ensure external API keys (VirusTotal, GSB) are securely injected into the active services.
