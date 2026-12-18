"""
extension.py — Dedicated API endpoints for the SHA browser extension.

All endpoints here are designed to be consumed by the browser extension.
Most support optional JWT auth — they work without login but provide
richer data (e.g. personalised blocklist, blocked count) when logged in.

Endpoints:
  GET  /api/extension/config          — Dynamic config (thresholds, backend URL, etc.)
  GET  /api/extension/stats           — Extension badge stats (threats blocked today)
  POST /api/extension/false-positive  — Report a scan result as a false positive
  GET  /api/extension/allowlist       — Get the user's persisted allow-list
  POST /api/extension/allowlist       — Add a domain to the user's allow-list
  DELETE /api/extension/allowlist     — Remove a domain from the user's allow-list
"""
import logging
from datetime import datetime, timedelta, UTC
from urllib.parse import urlparse

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity, verify_jwt_in_request

from app.models.scan import Scan
from app import db

logger = logging.getLogger(__name__)
extension_bp = Blueprint('extension', __name__)


def _optional_user_id():
    """Returns the current user_id if a valid JWT is present, else None."""
    try:
        verify_jwt_in_request(optional=True)
        return get_jwt_identity()
    except Exception:
        return None


# ── Dynamic Config ─────────────────────────────────────────────────────────────
@extension_bp.route('/config', methods=['GET'])
def get_config():
    """
    Return dynamic configuration for the extension.
    No hardcoded thresholds in the extension — it pulls them from here.
    """
    from flask import current_app
    return jsonify({
        'phishing_threshold':    current_app.config.get('EXT_PHISHING_THRESHOLD', 75),
        'suspicious_threshold':  current_app.config.get('EXT_SUSPICIOUS_THRESHOLD', 50),
        'cache_ttl_minutes':     current_app.config.get('EXT_CACHE_TTL_MINUTES', 10),
        'rescan_interval_minutes': current_app.config.get('EXT_RESCAN_INTERVAL_MINUTES', 10),
        'api_version':           '3.0',
        'backend_healthy':       True,
    }), 200


# ── Extension Stats (Badge Counter) ───────────────────────────────────────────
@extension_bp.route('/stats', methods=['GET'])
def get_extension_stats():
    """
    Returns threat stats for the extension icon badge.
    Works without auth (returns global anonymised counts).
    Returns personalised stats when authenticated.
    """
    user_id = _optional_user_id()
    today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)

    if user_id:
        # Personalised stats for logged-in user
        blocked_today = Scan.query.filter(
            Scan.user_id == user_id,
            Scan.status.in_(['phishing', 'suspicious']),
            Scan.created_at >= today_start
        ).count()

        total_blocked = Scan.query.filter(
            Scan.user_id == user_id,
            Scan.status.in_(['phishing', 'suspicious'])
        ).count()

        total_scans = Scan.query.filter_by(user_id=user_id).count()
    else:
        # Anonymous — return zeros (extension will use local counter)
        blocked_today = 0
        total_blocked = 0
        total_scans   = 0

    return jsonify({
        'blocked_today': blocked_today,
        'total_blocked': total_blocked,
        'total_scans':   total_scans,
        'as_of':         datetime.now(UTC).isoformat(),
    }), 200


# ── False Positive Reporting ──────────────────────────────────────────────────
@extension_bp.route('/false-positive', methods=['POST'])
def report_false_positive():
    """
    Accept a false-positive report directly from the extension.
    No auth required — anonymous reports are accepted and flagged for review.
    """
    data = request.get_json(silent=True) or {}
    url  = data.get('url', '').strip()
    scan_id = data.get('scan_id')
    reason  = data.get('reason', 'User reported as false positive from extension')

    if not url:
        return jsonify({'error': 'Missing url'}), 400

    user_id = _optional_user_id()

    # If we have a scan_id, flag that specific scan record
    if scan_id:
        scan = db.session.get(Scan, scan_id)
        if scan:
            details = scan.details or {}
            details['false_positive_report'] = {
                'reported_at': datetime.now(UTC).isoformat(),
                'reported_by': user_id,
                'reason':      reason,
            }
            scan.details = details
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()

    logger.info(
        "False positive reported",
        extra={
            'event':   'false_positive_report',
            'url':     url,
            'scan_id': scan_id,
            'user_id': user_id,
        }
    )

    return jsonify({'success': True, 'message': 'False positive reported. Thank you!'}), 200


# ── Persistent Allow-list ──────────────────────────────────────────────────────
@extension_bp.route('/allowlist', methods=['GET'])
@jwt_required()
def get_allowlist():
    """Return the authenticated user's persisted domain allow-list."""
    from app.models.user import User
    user_id = get_jwt_identity()
    user    = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    prefs    = user.preferences or {}
    allowlist = prefs.get('extension_allowlist', [])
    return jsonify({'allowlist': allowlist, 'count': len(allowlist)}), 200


@extension_bp.route('/allowlist', methods=['POST'])
@jwt_required()
def add_to_allowlist():
    """Add a domain to the authenticated user's persisted allow-list."""
    from app.models.user import User
    data   = request.get_json(silent=True) or {}
    domain = data.get('domain', '').strip().lower()

    if not domain:
        # Try to extract from URL if a full URL was passed
        url = data.get('url', '').strip()
        try:
            domain = urlparse(url).hostname or ''
        except Exception:
            pass

    if not domain:
        return jsonify({'error': 'Missing domain'}), 400

    user_id = get_jwt_identity()
    user    = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    prefs     = user.preferences or {}
    allowlist = prefs.get('extension_allowlist', [])

    if domain not in allowlist:
        allowlist.append(domain)
        prefs['extension_allowlist'] = allowlist
        user.preferences = prefs
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            return jsonify({'error': 'Database error'}), 500

    return jsonify({'success': True, 'domain': domain, 'allowlist': allowlist}), 200


@extension_bp.route('/allowlist', methods=['DELETE'])
@jwt_required()
def remove_from_allowlist():
    """Remove a domain from the authenticated user's persisted allow-list."""
    from app.models.user import User
    data   = request.get_json(silent=True) or {}
    domain = data.get('domain', '').strip().lower()

    if not domain:
        return jsonify({'error': 'Missing domain'}), 400

    user_id = get_jwt_identity()
    user    = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    prefs     = user.preferences or {}
    allowlist = prefs.get('extension_allowlist', [])

    if domain in allowlist:
        allowlist.remove(domain)
        prefs['extension_allowlist'] = allowlist
        user.preferences = prefs
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            return jsonify({'error': 'Database error'}), 500

    return jsonify({'success': True, 'domain': domain, 'allowlist': allowlist}), 200
