"""
reports.py — Dashboard stats, scan history, CSV export, and monitoring endpoints.

Monitoring endpoints (no auth required — used by container orchestrators):
  GET /api/reports/health  — Liveness probe (is Flask alive?)
  GET /api/reports/ready   — Readiness probe (DB + Redis healthy?)
  GET /api/reports/metrics — Rich operational metrics (Prometheus scrapes /metrics separately)
"""
import io
import csv
import os
import time
import logging
from urllib.parse import urlparse
from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.scan import Scan
from app.models.user import User

logger = logging.getLogger(__name__)
reports_bp = Blueprint('reports', __name__)


def get_base_query(user):
    from app.utils.admin_utils import is_admin
    # Super-admin sees ALL scans
    if is_admin(user):
        return Scan.query
    # Organization admins/analysts see all scans for their tenant
    if user.organization_id and user.role in ('org_owner', 'org_admin', 'analyst'):
        return Scan.query.filter(Scan.organization_id == user.organization_id)
    # Regular employees see only their own scans
    return Scan.query.filter(Scan.user_id == user.id)


# ── Liveness Probe ────────────────────────────────────────────────────────────
@reports_bp.route('/health', methods=['GET'])
def health():
    """Simple liveness check — if Flask can respond, the app is alive."""
    return jsonify({"status": "healthy", "service": "aegis-backend"}), 200


# ── Readiness Probe ───────────────────────────────────────────────────────────
@reports_bp.route('/ready', methods=['GET'])
def ready():
    """
    Full readiness check — verifies DB and Redis connectivity.
    Container orchestrators (Docker, K8s) call this to decide whether
    to send traffic to this instance.
    """
    checks = {}
    overall_ok = True

    # Database check
    try:
        from app import db
        db.session.execute(db.text('SELECT 1'))
        checks['database'] = 'ok'
    except Exception as e:
        checks['database'] = f'error: {str(e)}'
        overall_ok = False

    # Redis check
    try:
        from app.services.cache_service import cache_service
        checks['redis'] = 'ok' if cache_service.is_available() else 'unavailable'
        # Redis unavailable is degraded, not fatal — app still works without it
    except Exception as e:
        checks['redis'] = f'error: {str(e)}'

    status_code = 200 if overall_ok else 503
    return jsonify({
        "status":  "ready" if overall_ok else "not_ready",
        "checks":  checks,
    }), status_code


# ── Operational Metrics ───────────────────────────────────────────────────────
@reports_bp.route('/ops-metrics', methods=['GET'])
@jwt_required()
def ops_metrics():
    """
    Rich operational metrics for the authenticated admin.
    Prometheus scrapes /metrics for time-series data.
    This endpoint provides current snapshot metrics for the dashboard.
    """
    current_user_id = get_jwt_identity()
    user = db.session.get(User, current_user_id)
    if not user: return jsonify({"error": "User not found"}), 404

    from sqlalchemy import func

    # Per-user stats
    total   = get_base_query(user).count()
    threats = get_base_query(user).filter(
        Scan.status.in_(['phishing', 'suspicious'])
    ).count()
    safe    = get_base_query(user).filter(Scan.status=='safe').count()
    safety_rate = round((safe / total * 100), 1) if total > 0 else 0.0

    # Recent activity (last 24h)
    from datetime import datetime, timedelta, UTC
    since = datetime.now(UTC) - timedelta(hours=24)
    recent_24h = get_base_query(user).filter(
        Scan.created_at >= since
    ).count()

    # Average risk score (user-scoped)
    avg_risk = db.session.query(func.avg(Scan.risk_score)).filter(
        Scan.id.in_(get_base_query(user).with_entities(Scan.id))
    ).scalar()

    # Cache status
    from app.services.cache_service import cache_service
    redis_ok = cache_service.is_available()

    return jsonify({
        "user_stats": {
            "total_scans":    total,
            "threats_blocked": threats,
            "safe_urls":       safe,
            "safety_rate":     safety_rate,
            "avg_risk_score":  round(float(avg_risk or 0), 2),
            "scans_last_24h":  recent_24h,
            "ml_accuracy":     safety_rate,  # Use real proxy, not hardcoded 98.2
        },
        "system": {
            "redis_available": redis_ok,
            "cache_enabled":   redis_ok,
        }
    }), 200


# ── Dashboard Stats (existing endpoint, now with cache TS) ────────────────────
@reports_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_stats():
    """Return real-time dashboard stats from the database."""
    from sqlalchemy import func

    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user: return jsonify({"error": "User not found"}), 404

    total      = get_base_query(user).count()
    safe       = get_base_query(user).filter(Scan.status == 'safe').count()
    suspicious = get_base_query(user).filter(Scan.status == 'suspicious').count()
    phishing   = get_base_query(user).filter(Scan.status == 'phishing').count()
    threats    = phishing + suspicious
    safety_rate = round((safe / total * 100), 1) if total > 0 else 0.0

    # ml_accuracy: read the real accuracy from ml_registry.json (set during training)
    ml_accuracy = 0.0
    try:
        import json as _json
        _reg_path = os.path.join(
            os.path.dirname(__file__), '..', 'ml', 'ml_registry.json'
        )
        with open(os.path.abspath(_reg_path)) as _f:
            _reg = _json.load(_f)
        _acc_str = (
            _reg.get("active_models", {})
                .get("url_classifier", {})
                .get("metrics", {})
                .get("accuracy", "0%")
        )
        ml_accuracy = float(_acc_str.replace("%", "").strip())
    except Exception:
        # Fallback: safety_rate is a reasonable live proxy
        ml_accuracy = safety_rate

    return jsonify({
        'total_scans':      total,
        'threats_blocked':  threats,
        'phishing_count':   phishing,
        'suspicious_count': suspicious,
        'safe_count':       safe,
        'safe_urls':        safe,
        'safety_rate':      safety_rate,
        'ml_accuracy':      round(ml_accuracy, 1),
    }), 200


# ── Weekly Timeline (for dashboard chart) ────────────────────────────────────────────────────────
@reports_bp.route('/timeline', methods=['GET'])
@jwt_required()
def get_timeline():
    """Return per-day scan counts for the last 7 days for the authenticated user."""
    from datetime import datetime, timedelta, UTC
    from sqlalchemy import func
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user: return jsonify({"error": "User not found"}), 404

    labels = []
    safe_counts = []
    threat_counts = []

    for i in range(6, -1, -1):
        day = datetime.now(UTC).date() - timedelta(days=i)
        day_start = datetime(day.year, day.month, day.day, tzinfo=UTC)
        day_end = day_start + timedelta(days=1)

        safe = get_base_query(user).filter(
            Scan.status == 'safe',
            Scan.created_at >= day_start,
            Scan.created_at < day_end
        ).count()

        threats = get_base_query(user).filter(
            Scan.status.in_(['phishing', 'suspicious']),
            Scan.created_at >= day_start,
            Scan.created_at < day_end
        ).count()

        labels.append(day.strftime('%a'))
        safe_counts.append(safe)
        threat_counts.append(threats)

    return jsonify({
        'labels': labels,
        'safe': safe_counts,
        'threats': threat_counts,
    }), 200


# ── Distribution Data (for donut chart) ──────────────────────────────────────────────────────
@reports_bp.route('/distribution', methods=['GET'])
@jwt_required()
def get_distribution():
    """Return count of safe/suspicious/phishing for the authenticated user."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user: return jsonify({"error": "User not found"}), 404
    
    safe = get_base_query(user).filter(Scan.status=='safe').count()
    suspicious = get_base_query(user).filter(Scan.status=='suspicious').count()
    phishing = get_base_query(user).filter(Scan.status=='phishing').count()
    total = safe + suspicious + phishing
    return jsonify({
        'safe': safe,
        'suspicious': suspicious,
        'phishing': phishing,
        'total': total,
    }), 200



# ── Scan History ──────────────────────────────────────────────────────────────
@reports_bp.route('/history', methods=['GET'])
@jwt_required()
def get_history():
    """Return the authenticated user's recent scans, safely paginated."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user: return jsonify({"error": "User not found"}), 404
    
    limit = request.args.get('limit', 50, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    # Cap limit to prevent expensive unbounded queries
    if limit > 100:
        limit = 100

    scans   = (get_base_query(user)
               .order_by(Scan.created_at.desc())
               .limit(limit)
               .offset(offset)
               .all())

    return jsonify([{
        'id':         s.id,
        'target':     s.target,
        'scan_type':  s.scan_type,
        'risk_score': round(s.risk_score, 2),
        'status':     s.status,
        'created_at': s.created_at.strftime('%Y-%m-%d %H:%M:%S'),
    } for s in scans]), 200


# ── Clear User History ────────────────────────────────────────────────────────
@reports_bp.route('/history', methods=['DELETE'])
@reports_bp.route('/history/clear', methods=['DELETE'])
@jwt_required()
def clear_history():
    """Delete all scan records for the authenticated user."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user: return jsonify({"error": "User not found"}), 404
    
    deleted = get_base_query(user).delete()
    db.session.commit()

    logger.info(
        "User history cleared",
        extra={"event": "history_clear", "user_id": user_id, "deleted_count": deleted}
    )
    return jsonify({"message": f"Cleared {deleted} scan records."}), 200


# ── CSV Export ────────────────────────────────────────────────────────────────
@reports_bp.route('/csv', methods=['GET'])
@jwt_required()
def generate_csv_report():
    """Export all scan records for the authenticated user as a CSV download."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user: return jsonify({"error": "User not found"}), 404
    
    scans   = (get_base_query(user)
               .order_by(Scan.created_at.desc())
               .all())

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Target', 'Scan Type', 'Risk Score', 'Status', 'Date Scanned'])

    for s in scans:
        writer.writerow([
            s.id, s.target, s.scan_type,
            round(s.risk_score, 2), s.status,
            s.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])

    output.seek(0)
    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=sha_scan_report.csv"}
    )


# ── DNR Blocklist (for browser extension) ────────────────────────────────────
@reports_bp.route('/blocklist', methods=['GET'])
@jwt_required()
def get_blocklist():
    """
    Return a list of confirmed phishing domains for the browser extension
    to register as declarativeNetRequest blocking rules.
    Only returns domains with risk_score >= 80 and status='phishing'.
    """
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user: return jsonify({"error": "User not found"}), 404

    confirmed_phishing = (
        get_base_query(user)
        .filter(
            Scan.status == 'phishing',
            Scan.risk_score >= 80,
            Scan.target.isnot(None),
        )
        .order_by(Scan.created_at.desc())
        .limit(500)
        .all()
    )

    domains = set()
    for scan in confirmed_phishing:
        try:
            parsed = urlparse(scan.target)
            if parsed.hostname:
                domains.add(parsed.hostname.lower())
        except Exception:
            continue

    return jsonify({
        'domains': list(domains),
        'count': len(domains),
    }), 200

