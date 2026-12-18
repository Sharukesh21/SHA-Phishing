# MLOPS.md — SHA Phishing Detection System: ML Engineering & Model Lifecycle

## 1. Current Production Model

| Field | Value |
|---|---|
| Model ID | `phishing-rf-url` |
| Version | `v1.0.0` |
| Algorithm | Random Forest Classifier (`sklearn.ensemble.RandomForestClassifier`) |
| Artifact | `app/ml/saved_models/rf_url_model.pkl` |
| Artifact SHA-256 | `b3d95ff1f35ae7050b949b48ed42ae860f22c53b2306610507508e2739c6091e` |
| Feature Schema Version | `v1` |
| Feature Count | 15 |
| Status | PRODUCTION |
| Training Framework | scikit-learn (via joblib serialization) |
| Created | 2026-08-03 |
| Training Dataset | UNKNOWN / NOT CURRENTLY TRACKED |
| Accuracy | UNKNOWN / NOT CURRENTLY TRACKED (no evaluation dataset available) |
| Precision/Recall/F1 | UNKNOWN / NOT CURRENTLY TRACKED |

> **IMPORTANT**: Evaluation metrics are marked as NOT CURRENTLY TRACKED because no labelled holdout/test dataset exists in the repository. Metrics claimed anywhere without a verifiable eval dataset are fabricated and must NOT be trusted.

---

## 2. Feature Schema (v1)

The production model `phishing-rf-url v1.0.0` is trained on exactly these 15 features, in this order:

```
1.  url_length
2.  domain_length
3.  path_length
4.  count_dots
5.  count_hyphens
6.  count_at
7.  count_question
8.  count_equal
9.  count_percent
10. has_ip
11. is_https
12. num_subdomains
13. suspicious_words_count
14. count_slashes
15. query_length
```

The feature schema is defined in [`app/ml/ml_registry.json`](app/ml/ml_registry.json) and validated at inference time by [`app/ml/inference/predictor.py`](app/ml/inference/predictor.py).

**Schema Compatibility Rule:**  
A model must NEVER be loaded if its declared `feature_schema_version` in the registry does not match the schema its artifact was trained on. The `predictor.py` singleton reads feature names exclusively from the registry entry, ensuring that the model and feature extractor stay synchronized.

---

## 3. Model Registry

The model registry lives at [`app/ml/ml_registry.json`](app/ml/ml_registry.json).

### Registry Structure

```json
{
    "active_models": {
        "url_classifier": {
            "model_id": "phishing-rf-url",
            "version": "v1.0.0",
            "artifact_reference": "rf_url_model.pkl",
            "checksum_sha256": "<sha256 of artifact>",
            "feature_schema_version": "v1",
            "feature_names": [...],
            "metrics": { ... },
            "status": "PRODUCTION",
            "created_at": "<timestamp>"
        }
    },
    "history": [ ...retired model entries... ]
}
```

### Model Statuses

| Status | Meaning |
|---|---|
| `PRODUCTION` | Currently serving predictions |
| `RETIRED` | Previously production; demoted or rolled back |

Future statuses `DRAFT`, `VALIDATED`, `STAGED`, `FAILED` may be introduced when a training pipeline exists.

---

## 4. Model Loading & Artifact Integrity

The `PhishingPredictor` singleton ([`app/ml/inference/predictor.py`](app/ml/inference/predictor.py)) performs these checks **before** loading any artifact:

1. **Registry existence** – Refuses to load if `ml_registry.json` is missing.
2. **Artifact reference** – Resolves the `artifact_reference` path strictly within the `saved_models/` directory. Path traversal attempts (e.g. `../../etc/passwd`) are logged and rejected.
3. **Artifact existence** – Falls back to heuristic if the file is absent rather than crashing.
4. **SHA-256 checksum** – Computes the artifact hash and compares it to `checksum_sha256` in the registry. If the hash does not match, the model is **not loaded** and the system logs `Model integrity validation failed!`. The predictor falls back to the deterministic heuristic — never silently serves stale or tampered artifacts.
5. **joblib load** – Only after all above checks pass.

The singleton is loaded **once at process start**, not per-request, preventing per-request disk I/O.

---

## 5. Model Lifecycle

```
TRAINING SCRIPT (train_model.py)
        ↓
Compute artifact SHA-256
        ↓
Write entry to ml_registry.json (status: DRAFT/VALIDATED)
        ↓
Human review of evaluation metrics
        ↓
POST /api/ml/promote  (super_admin only)
        ↓
Registry entry → status: PRODUCTION
Previous entry → status: RETIRED, moved to history[]
        ↓
Server restart required to load new artifact into memory
        ↓
MONITORING via GET /api/ml/drift
        ↓
If problem detected:
    POST /api/ml/rollback  (super_admin only)
        ↓
Registry restored to previous RETIRED entry
Server restart required
```

### Key Lifecycle Rules

- **No automatic promotion.** Production promotion always requires a human super_admin calling `POST /api/ml/promote`.
- **No automatic rollback.** Rollback is always a deliberate super_admin action.
- **No automatic retraining.** Drift signals do not trigger retraining.
- **No automatic threshold changes.** Drift monitoring is informational only.

---

## 6. Model Management API

All endpoints require a valid JWT. Mutation endpoints require `super_admin` role.

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/ml/registry` | Any user | Full registry JSON |
| GET | `/api/ml/active-model` | Any user | Active model metadata + runtime state |
| GET | `/api/ml/feature-importance` | Any user | Global RF feature importances (not SHAP) |
| GET | `/api/ml/drift` | Any user | Prediction drift signals (last 500 scans) |
| POST | `/api/ml/promote` | super_admin | Promote a new model entry to PRODUCTION |
| POST | `/api/ml/rollback` | super_admin | Roll back to the previously RETIRED version |

### Drift Endpoint

`GET /api/ml/drift` analyses the last 500 URL scans and returns:

```json
{
  "status": "NORMAL | DRIFT_WARNING | DRIFT_DETECTED",
  "note": "Drift signals are informational only...",
  "prediction_distribution": { "safe_pct": 80.0, "phishing_pct": 15.0, ... },
  "avg_risk_score": 32.4,
  "feature_extraction_failure_rate_pct": 0.0,
  "drift_signals": [],
  "thresholds": { "phishing_warn_pct": 50.0, "phishing_critical_pct": 75.0 }
}
```

Drift thresholds are configurable via environment variables `DRIFT_PHISHING_WARN_PCT` and `DRIFT_PHISHING_CRITICAL_PCT`. Defaults are 50% and 75%.

---

## 7. Prediction Traceability

Every scan result (URL and email) now persists:

```json
"details": {
    "model_version": "phishing-rf-url-v1.0.0",
    "ml_source": "local_model | microservice | heuristic",
    "confidence": 87.4,
    "explanation": { ... }
}
```

Historical scans retain their original `model_version` field permanently. If the production model changes to `v2.0.0`, all prior scan records will still correctly reflect `v1.0.0`.

---

## 8. Email Scanning

The email classifier does not currently have a trained `.pkl` model. Email risk assessment uses the rule-based heuristic in `predict_email()`:

- `has_suspicious_links` → +40 risk
- `urgent_language` → +30 risk  
- `sender_mismatch` → +40 risk

This is clearly identified as `email-heuristic-v1` in all API responses and database records.

---

## 9. Serialization Security

The model uses `joblib` serialization (which uses `pickle` internally). This is a known deserialization risk for **untrusted** artifacts. The system mitigates this by:

1. Only loading artifacts from the `app/ml/saved_models/` directory (path traversal blocked).
2. SHA-256 checksum validation before loading.
3. No endpoint allows arbitrary model upload or path specification.
4. Super-admin promotion only updates registry metadata — it does not load arbitrary files directly.

**What the system does NOT do:**
- It does NOT use a safe serialization format like ONNX or safetensors at this time. That is a future hardening item.
- It does NOT use signed artifacts. Checksum provides integrity but not authenticity.

---

## 10. Reproducibility

Training reproducibility is limited by the state of the training code in `app/ml/training/train_model.py`.

| Factor | Current Status |
|---|---|
| Random seed | `random_state=42` (hardcoded) |
| Python version | UNKNOWN / NOT TRACKED |
| scikit-learn version | UNKNOWN / NOT TRACKED at artifact level |
| Training dataset | UNKNOWN / NOT TRACKED (no dataset in repo) |
| Feature schema | Tracked in `ml_registry.json` |
| Hyperparameters | `n_estimators=100, random_state=42` (currently hardcoded) |

**Reproducibility limitations:** The training script (`train_model.py`) contains a bug (`__dirname` is a Node.js global, not Python) and uses 3 primitive features rather than the 15-feature schema the production model was actually trained with. The script is not currently executable. Fixing the training script fully is Phase 9 work.

---

## 11. What This System Does NOT Automatically Do

- ❌ Does NOT automatically retrain the model
- ❌ Does NOT automatically promote models
- ❌ Does NOT automatically roll back on errors
- ❌ Does NOT automatically change detection thresholds
- ❌ Does NOT generate ground-truth labels from predictions
- ❌ Does NOT treat user feedback as ground truth
- ❌ Does NOT claim prediction distribution equals accuracy
- ❌ Does NOT implement canary or shadow mode (future work)
- ❌ Does NOT use a safe serialization format (future hardening)
- ❌ Does NOT provide per-prediction SHAP values (uses global RF importances)

---

## 12. Model Drift Monitoring Limitations

The drift endpoint measures **prediction distribution changes**, not model accuracy drift. Without ground-truth labels on production scans:

```
prediction distribution ≠ accuracy
```

A rising phishing rate may mean the model is detecting more phishing OR that the model is producing false positives. Without verified labels, the two cannot be distinguished from this signal alone.

---

## 13. Feature Importance Notes

`GET /api/ml/feature-importance` returns **global Random Forest feature importances** (`feature_importances_` from the `RandomForestClassifier`). These are:

- Averaged across all trees
- Based on Gini impurity reduction
- **Not** per-prediction SHAP values
- **Not** guaranteed to reflect causal importance

Per-prediction SHAP values would require SHAP library integration (Phase 9+).

---

## 14. Model Feedback & Labeling

There is currently no analyst feedback or false-positive reporting workflow. When implemented:

- Feedback must be separated as `SYSTEM_PREDICTION` vs `HUMAN_VERIFIED_LABEL`
- Unverified user corrections must never trigger retraining
- Label source, timestamp, and reviewer must be tracked

---

## 15. Phase 9 Prerequisites

- Fix `train_model.py` to use the correct 15-feature schema and valid Python paths
- Add evaluation pipeline with a proper test/holdout dataset
- Record scikit-learn version in the registry at training time
- Implement dataset version hash tracking
- Investigate ONNX or safetensors export for safer serialization
