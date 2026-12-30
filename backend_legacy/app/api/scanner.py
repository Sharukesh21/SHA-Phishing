"""
scanner.py — API routes for URL and Email scanning.

With Celery enabled, scans are processed in the background:
  POST /api/scan/url     → { job_id }          (immediate response)
  GET  /api/scan/result/<job_id> → { status, result }  (polling)

This prevents heavy ML inference from blocking Gunicorn HTTP workers.
If Celery/Redis is unavailable, the endpoint falls back to synchronous
scanning so the app remains functional.
"""
import logging
import time as _time
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db, limiter
from app.models.user import User

logger = logging.getLogger(__name__)
scanner_bp = Blueprint('scanner', __name__)

def get_scan_limit():
    """Dynamic rate limit based on user tier and role."""
    from flask import current_app
    default_limit = current_app.config.get('RATE_LIMIT_DEFAULT', '10 per day')
    
    user_id = get_jwt_identity()
    if not user_id:
        return default_limit  # Unauthenticated or extension fallback limit
        
    user = db.session.get(User, user_id)
    if not user:
        return default_limit
        
    # test@aegis.com is the only permanent admin (unlimited)
    if user.email == 'test@aegis.com':
        return "1000000 per day" # Effectively unlimited
        
    # Check org tier (pro/enterprise = unlimited)
    if user.organization_id:
        from app.models.saas import Organization
        org = db.session.get(Organization, user.organization_id)
        if org and org.tier in ('pro', 'enterprise', 'premium'):
            return "1000000 per day"
            
    # Default free plan
    return default_limit


# ── Fix 1: Cached Celery/Redis availability check ─────────────────────────────
# Previously: fresh TCP connection + ping on EVERY scan request (and called
# twice per URL scan — once in scanner.py, once inside run_visual()).
# Now: result is cached for 30 s. Only the first call per 30 s window pays
# the ~500 ms TCP timeout cost when Redis is down. All subsequent calls within
# that window return instantly from memory.
_celery_cache: dict = {'result': None, 'checked_at': 0.0}

def _celery_available() -> bool:
    """
    Check if Redis/Celery is reachable. Result cached for 30 s to avoid
    a fresh TCP connection + ping on every scan request.
    """
    now = _time.monotonic()
    if _celery_cache['result'] is not None and (now - _celery_cache['checked_at']) < 30.0:
        return _celery_cache['result']  # cached — return immediately

    try:
        import redis as redis_lib
        from flask import current_app
        url = current_app.config.get('REDIS_URL', 'redis://localhost:6379/0')
        r = redis_lib.from_url(url, socket_connect_timeout=0.5, socket_timeout=0.5)
        r.ping()
        _celery_cache.update({'result': True, 'checked_at': now})
        return True
    except Exception:
        _celery_cache.update({'result': False, 'checked_at': now})
        return False

@scanner_bp.route('/url', methods=['POST'])
@jwt_required(optional=True)
@limiter.limit(get_scan_limit)
def scan_url():
    data = request.get_json(silent=True) or {}
    url  = data.get('url', '').strip()

    if not url:
        return jsonify({"error": "Missing 'url' parameter"}), 400

    # ── Input Validation (Phase 5 Security Boundary) ──────────────────────────
    # validate_url_syntax: fast check (scheme, hostname, port) — NO DNS.
    # This allows phishing URLs on unresolvable/new domains to be analysed
    # by ML and heuristics.  DNS + SSRF checking happens inside the scanner
    # ONLY when an actual HTTP fetch is attempted (safe_get/safe_post).
    from app.utils.secure_http import validate_url_syntax, UnsafeURLError, SSRFBlockedError
    try:
        url = validate_url_syntax(url)
    except UnsafeURLError as e:
        return jsonify({"error": "Invalid URL", "detail": str(e)}), 400
    except SSRFBlockedError:
        return jsonify({"error": "Invalid URL", "detail": "URL is not permitted"}), 400

    current_user_id = get_jwt_identity()

    logger.info(
        "URL scan requested",
        extra={"event": "scan_request", "scan_type": "url",
               "user_id": current_user_id, "url_len": len(url)}
    )

    # Try Celery async path — only when Redis/Celery is reachable.
    # Returns { job_id } immediately so the HTTP worker is never blocked.
    # The frontend polls GET /api/scan/result/<job_id> until complete.
    if _celery_available():
        try:
            from app.tasks.scan_tasks import scan_url_task
            task = scan_url_task.delay(url, current_user_id)
            if task and task.id:
                return jsonify({"job_id": task.id}), 202
        except Exception as e:
            logger.warning(f"Celery dispatch failed ({type(e).__name__}), falling back to sync scan: {e}")
            # Fall through to synchronous scan below

    # Celery unavailable or Redis down — run synchronously (fast path)
    logger.warning(
        "Celery unavailable, running scan synchronously",
        extra={"event": "celery_fallback"}
    )
    from app.services.scanner_service import ScannerService
    result, status_code = ScannerService.scan_url(url, current_user_id)
    return jsonify(result), status_code


@scanner_bp.route('/email', methods=['POST'])
@jwt_required(optional=True)
@limiter.limit(get_scan_limit)
def scan_email():
    data    = request.get_json(silent=True) or {}
    content = data.get('content', '').strip()

    if not content:
        return jsonify({"error": "Missing 'content' parameter"}), 400

    if len(content) > 50000:
        return jsonify({"error": "Email content exceeds maximum allowed size (50KB)"}), 400

    current_user_id = get_jwt_identity()

    logger.info(
        "Email scan requested",
        extra={"event": "scan_request", "scan_type": "email", "user_id": current_user_id}
    )

    # Try Celery async path — only when Redis/Celery is reachable.
    # Returns { job_id } immediately so the HTTP worker is never blocked.
    if _celery_available():
        try:
            from app.tasks.scan_tasks import scan_email_task
            task = scan_email_task.delay(content, current_user_id)
            if task and task.id:
                return jsonify({"job_id": task.id}), 202
        except Exception as e:
            logger.warning(f"Celery email dispatch failed ({type(e).__name__}), falling back to sync scan: {e}")
            # Fall through to synchronous scan below

    # Celery unavailable or Redis down — run synchronously (fast path)
    logger.warning(
        "Celery unavailable, running email scan synchronously",
        extra={"event": "celery_fallback"}
    )
    from app.services.scanner_service import ScannerService
    result, status_code = ScannerService.scan_email(content, current_user_id)
    return jsonify(result), status_code
@scanner_bp.route('/email/eml', methods=['POST'])
@jwt_required(optional=True)
@limiter.limit(get_scan_limit)
def scan_email_eml():
    """V2.0: Scan a raw .eml file (for full header cryptography validation)."""
    if 'file' not in request.files:
        return jsonify({"error": "No file part in the request"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    if not file.filename.endswith('.eml') and not file.mimetype == 'message/rfc822':
        return jsonify({"error": "Invalid file type. Only .eml files are accepted."}), 400

    content_bytes = file.read(500000)  # Max 500KB
    content = content_bytes.decode('utf-8', errors='replace')

    if not content:
        return jsonify({"error": "Empty file"}), 400

    current_user_id = get_jwt_identity()

    logger.info(
        "Raw .eml scan requested",
        extra={"event": "scan_request", "scan_type": "email_eml", "user_id": current_user_id}
    )

    if _celery_available():
        try:
            from app.tasks.scan_tasks import scan_email_task
            task = scan_email_task.delay(content, current_user_id)
            if task and task.id:
                return jsonify({"job_id": task.id}), 202
        except Exception as e:
            logger.warning(f"Celery dispatch failed for .eml scan ({type(e).__name__}), falling back to sync: {e}")

    from app.services.scanner_service import ScannerService
    result, status_code = ScannerService.scan_email(content, current_user_id)
    return jsonify(result), status_code

@scanner_bp.route('/result/<job_id>', methods=['GET'])
@jwt_required(optional=True)
def get_scan_result(job_id):
    """
    Poll for the result of an async scan job.
    Returns:
      { status: "pending" }             — task still running
      { status: "complete", result: {} } — task finished
      { status: "failed", error: "" }   — task failed
    """
    try:
        from celery.result import AsyncResult
        from app import celery_app
        task = AsyncResult(job_id, app=celery_app)

        if task.state == 'PENDING' or task.state == 'STARTED':
            return jsonify({"status": "pending", "job_id": job_id}), 202

        elif task.state == 'SUCCESS':
            result = task.result
            
            # Security: Ensure the requester owns this scan result (admin bypasses)
            current_user_id = get_jwt_identity()
            from app.models.scan import Scan
            from app.utils.admin_utils import get_current_user, is_admin
            scan_record = db.session.get(Scan, result.get('scan_id'))
            if scan_record and scan_record.user_id:
                current_user = get_current_user()
                if not is_admin(current_user) and str(scan_record.user_id) != str(current_user_id):
                    return jsonify({"error": "Unauthorized to view this scan result"}), 403

            return jsonify({"status": "complete", "job_id": job_id, **result}), 200

        elif task.state == 'FAILURE':
            return jsonify({"status": "failed", "job_id": job_id,
                            "error": str(task.info)}), 500
        else:
            return jsonify({"status": task.state.lower(), "job_id": job_id}), 202

    except Exception as e:
        logger.error(
            "Failed to retrieve scan result",
            extra={"event": "result_error", "job_id": job_id, "error": str(e)}
        )
        return jsonify({"error": "Failed to retrieve result", "detail": str(e)}), 500


@scanner_bp.route('/explain', methods=['POST'])
@jwt_required()
def explain_scan():
    """Generate a structured explanation grounded in verified DB scan evidence."""
    from datetime import datetime
    from app.models.scan import Scan
    user_id = int(get_jwt_identity())
    data = request.get_json() or {}
    scan_id = data.get('scan_id')

    if not scan_id:
        return jsonify({"error": "scan_id is required"}), 400

    scan = Scan.query.filter_by(id=int(scan_id), user_id=user_id).first()
    if not scan:
        return jsonify({"error": "Scan not found"}), 404

    details = getattr(scan, 'details', None) or {}
    if not isinstance(details, dict):
        details = {}

    verdict = getattr(scan, 'status', 'unknown') or 'unknown'
    risk_score = getattr(scan, 'risk_score', None)
    confidence = details.get('confidence')
    raw_expl = details.get('explanation') or []
    indicators = raw_expl if isinstance(raw_expl, list) else ([str(raw_expl)] if raw_expl else [])

    evidence = [
        {
            "indicator": str(ind),
            "explanation": f"Detected signal: {ind}",
            "source": "SHA Detection Engine",
        }
        for ind in indicators[:10]
    ]

    summary = (
        f"Verdict '{verdict}' (risk score: {risk_score if risk_score is not None else 'unavailable'}) "
        f"based on {len(evidence)} verified indicator(s)."
    )
    return jsonify({
        "summary": summary,
        "evidence": evidence,
        "confidence": confidence,
        "risk_score": risk_score,
        "model": "sha-evidence-summarizer-v1",
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "limitations": [
            "Explanation reflects only verified indicators returned by the scan engine.",
        ],
    }), 200


@scanner_bp.route('/<int:scan_id>/timeline', methods=['GET'])
@jwt_required()
def get_scan_timeline(scan_id):
    """Return chronological persisted scan events for an owned scan."""
    from datetime import datetime
    from app.models.scan import Scan
    user_id = int(get_jwt_identity())
    scan = Scan.query.filter_by(id=scan_id, user_id=user_id).first()
    if not scan:
        return jsonify({"error": "Scan not found"}), 404

    ts = scan.created_at.isoformat() + "Z" if getattr(scan, 'created_at', None) else None
    events = [
        {
            "id": f"{scan.id}-submitted",
            "type": "submitted",
            "timestamp": ts,
            "status": "complete",
            "description": f"Scan #{scan.id} submitted",
        },
        {
            "id": f"{scan.id}-completed",
            "type": "completed",
            "timestamp": ts,
            "status": "complete",
            "description": f"Verdict recorded: {getattr(scan, 'status', 'unknown')}",
        },
    ]
    return jsonify({"scan_id": scan.id, "events": events}), 200


@scanner_bp.route('/email/forensics', methods=['POST'])
@jwt_required()
def email_forensics_endpoint():
    """Run Phase 14 email forensics (SPF/DKIM/DMARC, Reply-To mismatch, attachments) on .eml."""
    from app.services.email_forensics import analyze_raw_email, MAX_EMAIL_BYTES
    if 'file' in request.files:
        raw_bytes = request.files['file'].read(MAX_EMAIL_BYTES + 1)
    else:
        data = request.get_json() or {}
        raw_bytes = str(data.get('raw_email', '')).encode('utf-8')
    if not raw_bytes:
        return jsonify({"error": "No email content provided"}), 400
    if len(raw_bytes) > MAX_EMAIL_BYTES:
        return jsonify({"error": "Email exceeds 2 MB size limit"}), 413
    try:
        return jsonify(analyze_raw_email(raw_bytes)), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 413
