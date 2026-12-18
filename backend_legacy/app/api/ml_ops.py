"""
ml_ops.py — Model registry management API endpoints.

Access control:
    GET  /api/ml/registry      → any authenticated user (read-only)
    GET  /api/ml/active-model  → any authenticated user (read-only)
    POST /api/ml/promote       → super_admin only
    POST /api/ml/rollback      → super_admin only
    GET  /api/ml/drift         → any authenticated user (read-only)
    GET  /api/ml/feature-importance → any authenticated user (read-only)
"""
import json
import os
import logging
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.user import User

logger = logging.getLogger(__name__)
mlops_bp = Blueprint('mlops', __name__)

REGISTRY_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', 'ml', 'ml_registry.json')
)


def _load_registry():
    try:
        with open(REGISTRY_PATH, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error(f"Registry load failed: {e}")
        return {}


def _save_registry(data):
    with open(REGISTRY_PATH, 'w') as f:
        json.dump(data, f, indent=4)


def _require_super_admin():
    user_id = get_jwt_identity()
    if not user_id:
        return None, (jsonify({"error": "Authentication required"}), 401)
    user = db.session.get(User, user_id)
    if not user or user.role not in ('super_admin',) or user.email != 'test@aegis.com':
        # Also allow org_admin with super_admin role
        if not user or user.role != 'super_admin':
            return None, (jsonify({"error": "Forbidden. Super-admin only."}), 403)
    return user, None


@mlops_bp.route('/registry', methods=['GET'])
@jwt_required()
def get_registry():
    """Return the full model registry. Read-only for any authenticated user."""
    registry = _load_registry()
    return jsonify(registry), 200


@mlops_bp.route('/active-model', methods=['GET'])
@jwt_required()
def get_active_model():
    """Return metadata for the currently active production models."""
    registry = _load_registry()
    active = registry.get('active_models', {})
    
    # Also surface the live version from the loaded predictor singleton
    try:
        from app.ml.inference.predictor import predictor
        active['runtime'] = {
            'url_model_version': predictor.url_model_version,
            'url_model_loaded': predictor.url_model is not None,
            'feature_count': len(predictor.expected_features),
        }
    except Exception as e:
        active['runtime'] = {'error': str(e)}
        
    return jsonify(active), 200


@mlops_bp.route('/feature-importance', methods=['GET'])
@jwt_required()
def get_feature_importance():
    """
    Return global feature importances from the currently loaded model.
    Returns real data from the Random Forest or an empty list for heuristic mode.
    Clearly labelled as GLOBAL importance (not per-prediction SHAP).
    """
    try:
        from app.ml.inference.predictor import predictor
        if predictor.url_model is None:
            return jsonify({
                "type": "GLOBAL_IMPORTANCE",
                "model_version": predictor.url_model_version,
                "note": "Model not loaded — running in heuristic mode. No importance data available.",
                "feature_importances": []
            }), 200

        if not hasattr(predictor.url_model, 'feature_importances_'):
            return jsonify({
                "type": "GLOBAL_IMPORTANCE",
                "model_version": predictor.url_model_version,
                "note": "Model does not expose feature_importances_.",
                "feature_importances": []
            }), 200

        importances = predictor.url_model.feature_importances_.tolist()
        feature_names = predictor.expected_features

        paired = [
            {"feature": name, "importance": round(imp, 6)}
            for name, imp in zip(feature_names, importances)
        ]
        paired.sort(key=lambda x: x["importance"], reverse=True)

        return jsonify({
            "type": "GLOBAL_IMPORTANCE",
            "note": "These are global Random Forest feature importances, NOT per-prediction SHAP values.",
            "model_version": predictor.url_model_version,
            "feature_importances": paired
        }), 200

    except Exception as e:
        logger.error(f"Feature importance retrieval error: {e}")
        return jsonify({"error": "Could not retrieve feature importances"}), 500


@mlops_bp.route('/promote', methods=['POST'])
@jwt_required()
def promote_model():
    """
    Promote a registered model entry to PRODUCTION status.
    Requires super_admin.
    Body: { "model_type": "url_classifier", "model_id": "phishing-rf-url", "version": "v2.0.0", ... }
    NOTE: This updates the registry metadata only. Actual artifact replacement
    requires a server restart for the new singleton to load.
    """
    actor, err = _require_super_admin()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    model_type = data.get('model_type')
    if not model_type:
        return jsonify({"error": "model_type is required"}), 400

    registry = _load_registry()
    current_active = registry.get('active_models', {}).get(model_type)

    # Retire existing active model into history
    if current_active:
        history = registry.setdefault('history', [])
        retired = dict(current_active)
        retired['status'] = 'RETIRED'
        history.append(retired)

    # Set the new entry
    registry.setdefault('active_models', {})[model_type] = {
        **data,
        'status': 'PRODUCTION',
        'promoted_by': actor.email,
        'promoted_at': __import__('datetime').datetime.utcnow().isoformat() + 'Z',
    }

    _save_registry(registry)

    # Emit audit log entry
    logger.info(
        "MODEL_PROMOTED",
        extra={
            'event': 'model_promoted',
            'actor': actor.email,
            'model_type': model_type,
            'version': data.get('version'),
        }
    )

    return jsonify({
        "message": f"Model '{model_type}' promoted to PRODUCTION.",
        "note": "Server restart required for the new model to be loaded into memory."
    }), 200


@mlops_bp.route('/rollback', methods=['POST'])
@jwt_required()
def rollback_model():
    """
    Roll back the production model for a model_type to the previously active version.
    Requires super_admin.
    Body: { "model_type": "url_classifier" }
    """
    actor, err = _require_super_admin()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    model_type = data.get('model_type')
    if not model_type:
        return jsonify({"error": "model_type is required"}), 400

    registry = _load_registry()
    history = registry.get('history', [])

    # Find the most recent RETIRED entry for this model_type
    prev = None
    for entry in reversed(history):
        if entry.get('model_type') == model_type or model_type in str(entry):
            prev = entry
            break

    if not prev:
        return jsonify({"error": f"No rollback target found for model_type '{model_type}'"}), 404

    # Retire current
    current = registry.get('active_models', {}).get(model_type)
    if current:
        current['status'] = 'RETIRED'
        history.append(dict(current))

    # Restore prev as PRODUCTION
    prev_restored = {**prev, 'status': 'PRODUCTION',
                     'rolled_back_by': actor.email,
                     'rolled_back_at': __import__('datetime').datetime.utcnow().isoformat() + 'Z'}
    registry['active_models'][model_type] = prev_restored
    history.remove(prev)
    _save_registry(registry)

    logger.info(
        "MODEL_ROLLBACK",
        extra={
            'event': 'model_rollback',
            'actor': actor.email,
            'model_type': model_type,
            'target_version': prev.get('version'),
        }
    )

    return jsonify({
        "message": f"Rolled back '{model_type}' to version {prev.get('version')}.",
        "note": "Server restart required for the rollback to take effect in memory."
    }), 200


@mlops_bp.route('/drift', methods=['GET'])
@jwt_required()
def get_drift_stats():
    """
    Return lightweight prediction drift signals derived from recent scan history.
    This is informational only — it does NOT change thresholds or the detector.
    """
    from app.models.scan import Scan
    from sqlalchemy import func, case

    try:
        # Use last 500 URL scans for drift analysis
        recent_scans = (
            db.session.query(Scan)
            .filter(Scan.scan_type == 'url')
            .order_by(Scan.created_at.desc())
            .limit(500)
            .all()
        )

        if len(recent_scans) < 20:
            return jsonify({
                "status": "INSUFFICIENT_DATA",
                "message": "Fewer than 20 URL scans available for drift analysis.",
                "sample_count": len(recent_scans)
            }), 200

        counts = {"safe": 0, "suspicious": 0, "phishing": 0}
        risk_scores = []
        feature_errors = 0

        for scan in recent_scans:
            counts[scan.status] = counts.get(scan.status, 0) + 1
            risk_scores.append(scan.risk_score)
            if scan.details and not scan.details.get('features'):
                feature_errors += 1

        total = len(recent_scans)
        phishing_rate = counts.get('phishing', 0) / total * 100
        suspicious_rate = counts.get('suspicious', 0) / total * 100
        avg_risk = sum(risk_scores) / len(risk_scores) if risk_scores else 0
        feature_error_rate = feature_errors / total * 100

        # Simple drift threshold logic — informational only
        PHISHING_WARN_THRESHOLD = float(os.environ.get('DRIFT_PHISHING_WARN_PCT', 50))
        PHISHING_CRITICAL_THRESHOLD = float(os.environ.get('DRIFT_PHISHING_CRITICAL_PCT', 75))

        drift_status = "NORMAL"
        drift_signals = []

        if phishing_rate >= PHISHING_CRITICAL_THRESHOLD:
            drift_status = "DRIFT_DETECTED"
            drift_signals.append({
                "signal": "phishing_rate_critical",
                "message": f"Phishing detection rate is {phishing_rate:.1f}%, exceeding critical threshold of {PHISHING_CRITICAL_THRESHOLD}%."
            })
        elif phishing_rate >= PHISHING_WARN_THRESHOLD:
            drift_status = "DRIFT_WARNING"
            drift_signals.append({
                "signal": "phishing_rate_elevated",
                "message": f"Phishing detection rate is {phishing_rate:.1f}%, above warning threshold of {PHISHING_WARN_THRESHOLD}%."
            })

        if feature_error_rate > 10:
            drift_signals.append({
                "signal": "high_feature_extraction_failures",
                "message": f"{feature_error_rate:.1f}% of recent scans had missing feature data."
            })

        return jsonify({
            "status": drift_status,
            "note": "Drift signals are informational only. They do NOT automatically change detection thresholds or switch models.",
            "sample_count": total,
            "prediction_distribution": {
                "safe_pct": round(counts.get('safe', 0) / total * 100, 1),
                "suspicious_pct": round(suspicious_rate, 1),
                "phishing_pct": round(phishing_rate, 1),
            },
            "avg_risk_score": round(avg_risk, 1),
            "feature_extraction_failure_rate_pct": round(feature_error_rate, 1),
            "drift_signals": drift_signals,
            "thresholds": {
                "phishing_warn_pct": PHISHING_WARN_THRESHOLD,
                "phishing_critical_pct": PHISHING_CRITICAL_THRESHOLD,
            }
        }), 200

    except Exception as e:
        logger.error(f"Drift computation error: {e}")
        return jsonify({"error": "Could not compute drift statistics"}), 500
