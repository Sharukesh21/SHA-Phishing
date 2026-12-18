"""
health.py — Liveness, Readiness, and Dependency health endpoints.

Endpoints:
    GET /health/live   — Liveness probe (is the process alive?)
    GET /health/ready  — Readiness probe (can we serve traffic?)
    GET /health/detail — Full dependency breakdown (admin only)
"""
import logging
import time
import redis
from flask import Blueprint, jsonify, current_app, g
from sqlalchemy import text
from app import db

health_bp = Blueprint('health', __name__)
logger = logging.getLogger(__name__)


def _check_database(timeout: int = 3) -> dict:
    """Lightweight DB liveness check using a cheap SQL statement."""
    start = time.time()
    try:
        db.session.execute(text('SELECT 1'))
        latency_ms = round((time.time() - start) * 1000, 1)
        return {"status": "healthy", "latency_ms": latency_ms}
    except Exception as e:
        logger.warning("Database health check failed", extra={"event": "db_health_fail", "error": str(e)})
        return {"status": "unhealthy", "error": "Database unavailable"}


def _check_redis(timeout: int = 2) -> dict:
    """Check Redis availability."""
    redis_url = current_app.config.get('REDIS_URL')
    if not redis_url or not redis_url.startswith('redis'):
        return {"status": "disabled"}
    start = time.time()
    try:
        r = redis.from_url(redis_url, socket_connect_timeout=timeout)
        r.ping()
        latency_ms = round((time.time() - start) * 1000, 1)
        return {"status": "healthy", "latency_ms": latency_ms}
    except Exception as e:
        logger.warning("Redis health check failed", extra={"event": "redis_health_fail", "error": str(e)})
        return {"status": "unhealthy", "error": "Redis unavailable"}


def _check_workers() -> dict:
    """Check if any Celery workers are registered."""
    try:
        from app import celery_app
        inspector = celery_app.control.inspect(timeout=1.5)
        stats = inspector.stats()
        if stats:
            return {"status": "healthy", "worker_count": len(stats)}
        return {"status": "unhealthy", "error": "No workers responded"}
    except Exception as e:
        return {"status": "unknown", "error": "Worker inspection failed"}


@health_bp.route('/live', methods=['GET'])
def liveness():
    """
    Liveness probe: the application process is alive.
    Does NOT check dependencies — a slow DB must not kill the liveness probe.
    """
    return jsonify({
        "status": "healthy",
        "service": "sha-platform",
    }), 200


@health_bp.route('/ready', methods=['GET'])
def readiness():
    """
    Readiness probe: can this instance handle production traffic?
    Database is a required dependency.
    Redis is optional (degrades gracefully if unavailable).
    """
    timeout = current_app.config.get('HEALTH_CHECK_TIMEOUT', 3)
    checks = {}
    required_healthy = True
    has_degradation = False

    db_status = _check_database(timeout=timeout)
    checks['database'] = db_status
    if db_status['status'] != 'healthy':
        required_healthy = False

    redis_status = _check_redis(timeout=timeout)
    checks['redis'] = redis_status
    if redis_status['status'] == 'unhealthy':
        has_degradation = True  # Redis is optional — don't fail readiness

    if not required_healthy:
        overall = 'unhealthy'
        http_code = 503
    elif has_degradation:
        overall = 'degraded'
        http_code = 200  # Still serving traffic, just degraded
    else:
        overall = 'healthy'
        http_code = 200

    return jsonify({
        "status": overall,
        "service": "sha-platform",
        "checks": checks,
    }), http_code


@health_bp.route('/detail', methods=['GET'])
def detail():
    """
    Full dependency health breakdown.
    Intended for operators and monitoring tools only — protect in production.
    """
    timeout = current_app.config.get('HEALTH_CHECK_TIMEOUT', 3)

    db_status = _check_database(timeout=timeout)
    redis_status = _check_redis(timeout=timeout)
    worker_status = _check_workers()

    checks = {
        'database': db_status,
        'redis': redis_status,
        'workers': worker_status,
    }

    # Determine overall status from checks
    statuses = [v.get('status', 'unknown') for v in checks.values()]
    if 'unhealthy' in statuses:
        # Database unhealthy = unhealthy overall
        if db_status.get('status') == 'unhealthy':
            overall = 'unhealthy'
        else:
            overall = 'degraded'
    elif 'degraded' in statuses or 'unknown' in statuses:
        overall = 'degraded'
    else:
        overall = 'healthy'

    logger.info(
        "Health detail requested",
        extra={"event": "health_check", "status": overall}
    )

    return jsonify({
        "status": overall,
        "service": "sha-platform",
        "checks": checks,
    }), 200 if overall in ('healthy', 'degraded') else 503
