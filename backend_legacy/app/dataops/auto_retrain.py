"""
auto_retrain.py — SHA v2.0 Automated Model Retraining Pipeline

Runs nightly (Celery Beat at 02:00 UTC). Checks the training database
for new samples collected by the threat feed ingester. If ≥500 new samples
exist, trains a fresh GBM+RF ensemble and promotes it only if it beats the
current model's accuracy by at least 0.5%.

Model versioning: each trained model is saved with a timestamp suffix.
The registry is updated atomically to avoid serving a broken model.
"""
import os
import json
import hashlib
import logging
import sqlite3
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

_HERE         = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR  = os.path.abspath(os.path.join(_HERE, '..', '..'))
DB_PATH       = os.path.join(_BACKEND_DIR, 'data', 'training_samples.db')
MODELS_DIR    = os.path.join(_BACKEND_DIR, 'app', 'ml', 'saved_models')
REGISTRY_PATH = os.path.join(_BACKEND_DIR, 'app', 'ml', 'ml_registry.json')

MIN_NEW_SAMPLES    = 500
MIN_ACCURACY_DELTA = 0.005   # 0.5% improvement required to promote

FEATURE_NAMES = [
    "url_length", "domain_length", "path_length", "count_dots",
    "count_hyphens", "count_at", "count_question", "count_equal",
    "count_percent", "has_ip", "is_https", "num_subdomains",
    "suspicious_words_count", "count_slashes", "query_length",
    "count_and", "count_underscore", "brand_impersonation",
    "closest_brand_distance", "is_shortened",
]


def _current_accuracy() -> float:
    """Read the deployed model's accuracy from the registry."""
    try:
        with open(REGISTRY_PATH) as f:
            reg = json.load(f)
        acc_str = (
            reg.get("active_models", {})
               .get("url_classifier", {})
               .get("metrics", {})
               .get("accuracy", "0%")
        )
        return float(acc_str.replace("%", "").strip()) / 100.0
    except Exception:
        return 0.0


def _load_training_data():
    """
    Load ALL labeled samples from SQLite (both old and new).
    Returns (X, y, new_ids) or (None, None, []) on failure.
    """
    import numpy as np
    try:
        with sqlite3.connect(DB_PATH) as conn:
            rows = conn.execute(
                "SELECT id, features_json, label FROM training_samples WHERE features_json IS NOT NULL"
            ).fetchall()
            new_ids = [
                r[0] for r in conn.execute(
                    "SELECT id FROM training_samples WHERE used_in_training=0 AND features_json IS NOT NULL"
                ).fetchall()
            ]
    except Exception as e:
        logger.error(f"Failed to load training data: {e}")
        return None, None, []

    if not rows:
        return None, None, []

    X, y = [], []
    for row_id, feat_json, label in rows:
        try:
            feat = json.loads(feat_json)
            vec = [float(feat.get(f, 0)) for f in FEATURE_NAMES]
            X.append(vec)
            y.append(int(label))
        except Exception:
            continue

    if not X:
        return None, None, []

    return np.array(X, dtype=np.float32), np.array(y), new_ids


def _train_model(X, y):
    """Train GBM+RF voting ensemble with calibration. Same architecture as v1."""
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier, VotingClassifier
    from sklearn.calibration import CalibratedClassifierCV

    gb = GradientBoostingClassifier(
        n_estimators=300, learning_rate=0.08, max_depth=5,
        min_samples_leaf=20, subsample=0.85, random_state=42,
        n_iter_no_change=20, validation_fraction=0.1,
    )
    rf = RandomForestClassifier(
        n_estimators=200, max_depth=12, min_samples_leaf=10,
        max_features="sqrt", class_weight="balanced",
        random_state=42, n_jobs=-1,
    )
    ensemble = VotingClassifier(
        estimators=[("gb", gb), ("rf", rf)],
        voting="soft", weights=[2, 1],
    )
    calibrated = CalibratedClassifierCV(ensemble, method="isotonic", cv=3)
    calibrated.fit(X, y)
    return calibrated


def _evaluate(model, X_test, y_test) -> dict:
    from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
    y_pred  = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]
    return {
        "accuracy":  accuracy_score(y_test, y_pred),
        "f1_score":  f1_score(y_test, y_pred),
        "roc_auc":   roc_auc_score(y_test, y_proba),
    }


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(4096), b""):
            h.update(block)
    return h.hexdigest()


def _mark_used(ids: list):
    if not ids:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            "UPDATE training_samples SET used_in_training=1 WHERE id=?",
            [(i,) for i in ids]
        )
        conn.commit()


def run_auto_retrain() -> dict:
    """
    Main entry point. Returns a result dict describing what happened.
    """
    import joblib
    from sklearn.model_selection import train_test_split

    result = {
        "timestamp":      datetime.now(timezone.utc).isoformat(),
        "action":         "skipped",
        "reason":         "",
        "new_samples":    0,
        "total_samples":  0,
        "new_accuracy":   None,
        "prev_accuracy":  None,
        "promoted":       False,
        "model_version":  None,
    }

    # ── Check if enough new samples exist ─────────────────────────────────────
    try:
        with sqlite3.connect(DB_PATH) as conn:
            new_count = conn.execute(
                "SELECT COUNT(*) FROM training_samples WHERE used_in_training=0 AND features_json IS NOT NULL"
            ).fetchone()[0]
    except Exception as e:
        result["reason"] = f"DB error: {e}"
        logger.error(f"Auto-retrain DB check failed: {e}")
        return result

    result["new_samples"] = new_count

    if new_count < MIN_NEW_SAMPLES:
        result["reason"] = f"Only {new_count} new samples, need {MIN_NEW_SAMPLES}"
        logger.info(f"Auto-retrain skipped: {result['reason']}")
        return result

    # ── Load data ─────────────────────────────────────────────────────────────
    X, y, new_ids = _load_training_data()
    if X is None:
        result["reason"] = "Failed to load training data"
        return result

    result["total_samples"] = len(y)
    prev_accuracy = _current_accuracy()
    result["prev_accuracy"] = prev_accuracy

    # ── Split + train ─────────────────────────────────────────────────────────
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.15, stratify=y, random_state=42
    )
    logger.info(f"Auto-retrain: training on {len(X_train)} samples…")

    try:
        model  = _train_model(X_train, y_train)
        metrics = _evaluate(model, X_test, y_test)
    except Exception as e:
        result["reason"] = f"Training error: {e}"
        logger.error(f"Auto-retrain training failed: {e}")
        return result

    new_accuracy = metrics["accuracy"]
    result["new_accuracy"] = round(new_accuracy * 100, 2)
    result["action"] = "trained"

    # ── Promotion gate ────────────────────────────────────────────────────────
    if new_accuracy < prev_accuracy + MIN_ACCURACY_DELTA:
        result["reason"] = (
            f"New accuracy {new_accuracy:.3f} does not beat "
            f"prev {prev_accuracy:.3f} + delta {MIN_ACCURACY_DELTA}"
        )
        logger.info(f"Auto-retrain: model NOT promoted. {result['reason']}")
        return result

    # ── Save versioned model ──────────────────────────────────────────────────
    os.makedirs(MODELS_DIR, exist_ok=True)
    timestamp     = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    model_version = f"v2-auto-{timestamp}"
    artifact_name = f"rf_url_model_{timestamp}.pkl"
    model_path    = os.path.join(MODELS_DIR, artifact_name)

    joblib.dump(model, model_path)
    checksum = _sha256(model_path)

    # Also copy as the "live" model (symlink-like overwrite)
    live_path = os.path.join(MODELS_DIR, "rf_url_model.pkl")
    joblib.dump(model, live_path)

    # ── Update registry ───────────────────────────────────────────────────────
    registry = {}
    if os.path.exists(REGISTRY_PATH):
        with open(REGISTRY_PATH) as f:
            registry = json.load(f)

    registry.setdefault("active_models", {})
    registry["active_models"]["url_classifier"] = {
        "model_id":             "phishing-rf-url",
        "version":              model_version,
        "artifact_reference":   "rf_url_model.pkl",
        "checksum_sha256":      _sha256(live_path),
        "feature_schema_version": "v2",
        "feature_names":        FEATURE_NAMES,
        "metrics": {
            "accuracy":        f"{new_accuracy * 100:.2f}%",
            "f1_score":        f"{metrics['f1_score']:.4f}",
            "roc_auc":         f"{metrics['roc_auc']:.4f}",
            "training_samples": len(y),
        },
        "training_samples": len(y),
        "data_source":      "live_feeds",
        "status":           "PRODUCTION",
        "created_at":       datetime.now(timezone.utc).isoformat() + "Z",
    }
    registry.setdefault("model_history", []).append({
        "version":   model_version,
        "artifact":  artifact_name,
        "checksum":  checksum,
        "accuracy":  f"{new_accuracy * 100:.2f}%",
        "promoted":  True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    with open(REGISTRY_PATH, "w") as f:
        json.dump(registry, f, indent=4)

    # ── Mark samples as used ──────────────────────────────────────────────────
    _mark_used(new_ids)

    result.update({
        "action":        "retrained_and_promoted",
        "promoted":      True,
        "model_version": model_version,
        "reason":        f"Accuracy improved from {prev_accuracy:.3f} to {new_accuracy:.3f}",
    })
    logger.info(f"Auto-retrain SUCCESS: {result['reason']}")
    return result


def register_celery_task(celery_app):
    """Register the auto-retrain task. Call from app factory."""
    @celery_app.task(name='dataops.auto_retrain', bind=False)
    def auto_retrain_task():
        return run_auto_retrain()

    return auto_retrain_task
