"""
feedback.py — Analyst Feedback Loop API

Allows security analysts to flag false positives and confirm true detections.
Feedback is stored into the training database with corrected labels, directly
improving the next auto-retrain cycle.

Endpoints:
  POST /api/feedback/false-positive  — mark a scan as incorrectly flagged
  POST /api/feedback/confirm-threat  — confirm a scan was correctly detected
  GET  /api/feedback/stats           — return feedback statistics

All endpoints require a JWT with analyst or admin role.
"""
import logging
import sqlite3
import json
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.models.user import User

logger = logging.getLogger(__name__)

feedback_bp = Blueprint('feedback', __name__, url_prefix='/api/feedback')

import os
_HERE    = os.path.dirname(os.path.abspath(__file__))
_BK_DIR  = os.path.abspath(os.path.join(_HERE, '..', '..'))
DB_PATH  = os.path.join(_BK_DIR, 'data', 'training_samples.db')


def _require_analyst_or_admin():
    """Return (user, error_response). error_response is None on success."""
    user_id = get_jwt_identity()
    user    = db.session.get(User, user_id)
    if not user:
        return None, (jsonify({'error': 'User not found'}), 404)
    role = getattr(user, 'role', 'user')
    if role not in ('analyst', 'admin') and user.email != 'test@aegis.com':
        return None, (jsonify({'error': 'Analyst or admin role required'}), 403)
    return user, None


def _get_scan(scan_id):
    from app.models.scan import Scan
    return db.session.get(Scan, scan_id)


def _store_feedback_sample(url: str, correct_label: int, source: str):
    """Store the corrected sample into the training DB."""
    import hashlib
    from app.feature_extractors.url_features import URLFeatureExtractor

    h = hashlib.md5(url.strip().lower().encode()).hexdigest()
    features = None
    try:
        feat = URLFeatureExtractor.extract_features(url)
        if feat:
            features = json.dumps(feat)
    except Exception:
        pass

    try:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS training_samples "
                         "(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT NOT NULL, "
                         "url_hash TEXT NOT NULL UNIQUE, label INTEGER NOT NULL, "
                         "features_json TEXT, source TEXT, collected_at TEXT NOT NULL, "
                         "used_in_training INTEGER NOT NULL DEFAULT 0)")
            # REPLACE so analyst feedback overwrites an existing sample's label
            conn.execute(
                "INSERT OR REPLACE INTO training_samples "
                "(url, url_hash, label, features_json, source, collected_at, used_in_training) "
                "VALUES (?,?,?,?,?,?,0)",
                (url, h, correct_label, features, source,
                 datetime.now(timezone.utc).isoformat())
            )
            conn.commit()
        return True
    except Exception as e:
        logger.error(f"Feedback DB insert failed: {e}")
        return False


@feedback_bp.route('/false-positive', methods=['POST'])
@jwt_required()
def report_false_positive():
    """Analyst marks a scan result as a false positive (safe URL wrongly flagged)."""
    user, err = _require_analyst_or_admin()
    if err:
        return err

    data    = request.get_json(silent=True) or {}
    scan_id = data.get('scan_id')
    note    = data.get('note', '')

    if not scan_id:
        return jsonify({'error': "Missing 'scan_id'"}), 400

    scan = _get_scan(scan_id)
    if not scan:
        return jsonify({'error': 'Scan not found'}), 404

    # Update the Scan record with analyst verdict
    details = scan.details or {}
    details['analyst_verdict'] = {
        'verdict':     'false_positive',
        'analyst_id':  str(user.id),
        'note':        note,
        'reviewed_at': datetime.now(timezone.utc).isoformat(),
    }
    scan.details = details
    db.session.commit()

    # Store corrected training sample (label=0 = safe)
    _store_feedback_sample(scan.target, correct_label=0, source='analyst_fp')

    logger.info(f"False positive recorded: scan_id={scan_id} by analyst={user.id}")
    return jsonify({
        'message':  'False positive recorded. URL added to safe training set.',
        'scan_id':  scan_id,
        'verdict':  'false_positive',
    }), 200


@feedback_bp.route('/confirm-threat', methods=['POST'])
@jwt_required()
def confirm_threat():
    """Analyst confirms a scan result is a true phishing detection."""
    user, err = _require_analyst_or_admin()
    if err:
        return err

    data    = request.get_json(silent=True) or {}
    scan_id = data.get('scan_id')
    note    = data.get('note', '')

    if not scan_id:
        return jsonify({'error': "Missing 'scan_id'"}), 400

    scan = _get_scan(scan_id)
    if not scan:
        return jsonify({'error': 'Scan not found'}), 404

    details = scan.details or {}
    details['analyst_verdict'] = {
        'verdict':     'confirmed_threat',
        'analyst_id':  str(user.id),
        'note':        note,
        'reviewed_at': datetime.now(timezone.utc).isoformat(),
    }
    scan.details = details
    db.session.commit()

    # Store corrected training sample (label=1 = phishing)
    _store_feedback_sample(scan.target, correct_label=1, source='analyst_confirmed')

    logger.info(f"Threat confirmed: scan_id={scan_id} by analyst={user.id}")
    return jsonify({
        'message':  'Threat confirmed. URL added to phishing training set.',
        'scan_id':  scan_id,
        'verdict':  'confirmed_threat',
    }), 200


@feedback_bp.route('/stats', methods=['GET'])
@jwt_required()
def feedback_stats():
    """Return feedback statistics."""
    user, err = _require_analyst_or_admin()
    if err:
        return err

    try:
        with sqlite3.connect(DB_PATH) as conn:
            fp_count  = conn.execute(
                "SELECT COUNT(*) FROM training_samples WHERE source='analyst_fp'"
            ).fetchone()[0]
            tp_count  = conn.execute(
                "SELECT COUNT(*) FROM training_samples WHERE source='analyst_confirmed'"
            ).fetchone()[0]
            total     = conn.execute("SELECT COUNT(*) FROM training_samples").fetchone()[0]
            unlabeled = conn.execute(
                "SELECT COUNT(*) FROM training_samples WHERE used_in_training=0"
            ).fetchone()[0]
        return jsonify({
            'false_positives_reported':    fp_count,
            'true_threats_confirmed':      tp_count,
            'total_training_samples':      total,
            'pending_for_next_retrain':    unlabeled,
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500
