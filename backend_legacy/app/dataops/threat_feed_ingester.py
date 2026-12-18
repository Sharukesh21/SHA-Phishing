"""
threat_feed_ingester.py — SHA v2.0 Live Threat Intelligence DataOps Pipeline

Ingests real phishing URLs from:
  - PhishTank (online-valid JSON feed)
  - OpenPhish  (plain-text feed)
  - URLhaus    (abuse.ch REST API)

And safe URLs from:
  - Tranco Top-10k list

New URLs are feature-extracted and stored in a local SQLite training database
for use by the auto-retraining pipeline.

Celery Beat schedule: every 6 hours.
"""
import os
import json
import time
import hashlib
import logging
import sqlite3
import threading
from datetime import datetime, timezone, timedelta
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────────
_HERE        = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.abspath(os.path.join(_HERE, '..', '..'))
DB_PATH      = os.path.join(_BACKEND_DIR, 'data', 'training_samples.db')

# ── Feed URLs ──────────────────────────────────────────────────────────────────
PHISHTANK_URL = "https://data.phishtank.com/data/online-valid.json"
OPENPHISH_URL = "https://openphish.com/feed.txt"
URLHAUS_URL   = "https://urlhaus-api.abuse.ch/v1/urls/recent/"
TRANCO_URL    = "https://tranco-list.eu/top-1m.csv.zip"

MAX_PHISHTANK   = 500
MAX_OPENPHISH   = 300
MAX_URLHAUS     = 200
MAX_TRANCO_SAFE = 1000

HTTP_TIMEOUT  = 20  # seconds
RETRY_DELAYS  = [2, 5, 15]   # exponential back-off

# ── Database lock (SQLite is not thread-safe for concurrent writes) ────────────
_db_lock = threading.Lock()


def _ensure_db():
    """Create the training DB schema if it doesn't exist yet."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS training_samples (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                url              TEXT    NOT NULL,
                url_hash         TEXT    NOT NULL UNIQUE,
                label            INTEGER NOT NULL,  -- 1=phishing, 0=safe
                features_json    TEXT,
                source           TEXT,
                collected_at     TEXT    NOT NULL,
                used_in_training INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_label ON training_samples(label)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_used  ON training_samples(used_in_training)")
        conn.commit()


def _url_hash(url: str) -> str:
    return hashlib.md5(url.strip().lower().encode()).hexdigest()


def _is_duplicate(url_hash: str) -> bool:
    """Check if URL is already in the training DB."""
    try:
        with sqlite3.connect(DB_PATH) as conn:
            row = conn.execute(
                "SELECT 1 FROM training_samples WHERE url_hash=?", (url_hash,)
            ).fetchone()
            return row is not None
    except Exception:
        return False


def _store_sample(url: str, label: int, source: str, features: Optional[dict] = None):
    """Insert a new labeled URL into the training DB."""
    h = _url_hash(url)
    if _is_duplicate(h):
        return False
    features_json = json.dumps(features) if features else None
    with _db_lock:
        try:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute(
                    """INSERT OR IGNORE INTO training_samples
                       (url, url_hash, label, features_json, source, collected_at)
                       VALUES (?,?,?,?,?,?)""",
                    (url, h, label, features_json, source,
                     datetime.now(timezone.utc).isoformat())
                )
                conn.commit()
            return True
        except Exception as e:
            logger.error(f"DB insert failed for {url}: {e}")
            return False


def _extract_features(url: str) -> Optional[dict]:
    try:
        from app.feature_extractors.url_features import URLFeatureExtractor
        return URLFeatureExtractor.extract_features(url)
    except Exception as e:
        logger.debug(f"Feature extraction skipped for {url}: {e}")
        return None


def _fetch_with_retry(url: str, method: str = 'GET', **kwargs) -> Optional[requests.Response]:
    """HTTP fetch with exponential back-off retry."""
    for attempt, delay in enumerate([0] + RETRY_DELAYS, start=1):
        if delay:
            time.sleep(delay)
        try:
            resp = requests.request(method, url, timeout=HTTP_TIMEOUT, **kwargs)
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            logger.warning(f"[Attempt {attempt}] Fetch failed for {url}: {e}")
    return None


# ── Individual feed ingestors ──────────────────────────────────────────────────

def ingest_phishtank() -> int:
    """Fetch PhishTank online-valid JSON feed and store phishing URLs."""
    logger.info("Ingesting PhishTank feed…")
    resp = _fetch_with_retry(PHISHTANK_URL)
    if not resp:
        return 0
    try:
        entries = resp.json()
    except Exception as e:
        logger.error(f"PhishTank JSON parse error: {e}")
        return 0

    stored = 0
    for entry in entries[:MAX_PHISHTANK]:
        url = entry.get('url', '').strip()
        if not url:
            continue
        features = _extract_features(url)
        if _store_sample(url, label=1, source='phishtank', features=features):
            stored += 1

    logger.info(f"PhishTank: stored {stored} new samples")
    return stored


def ingest_openphish() -> int:
    """Fetch OpenPhish text feed."""
    logger.info("Ingesting OpenPhish feed…")
    resp = _fetch_with_retry(OPENPHISH_URL)
    if not resp:
        return 0

    stored = 0
    for line in resp.text.splitlines()[:MAX_OPENPHISH]:
        url = line.strip()
        if not url or not url.startswith('http'):
            continue
        features = _extract_features(url)
        if _store_sample(url, label=1, source='openphish', features=features):
            stored += 1

    logger.info(f"OpenPhish: stored {stored} new samples")
    return stored


def ingest_urlhaus() -> int:
    """Fetch URLhaus recent malicious URLs."""
    logger.info("Ingesting URLhaus feed…")
    resp = _fetch_with_retry(URLHAUS_URL, method='POST', data={'limit': MAX_URLHAUS})
    if not resp:
        return 0
    try:
        data = resp.json()
    except Exception as e:
        logger.error(f"URLhaus JSON parse error: {e}")
        return 0

    stored = 0
    for entry in data.get('urls', [])[:MAX_URLHAUS]:
        url = entry.get('url', '').strip()
        if not url:
            continue
        features = _extract_features(url)
        if _store_sample(url, label=1, source='urlhaus', features=features):
            stored += 1

    logger.info(f"URLhaus: stored {stored} new samples")
    return stored


def ingest_tranco_safe() -> int:
    """Sample safe URLs from Tranco top-1M list."""
    logger.info("Ingesting Tranco safe URL samples…")
    import zipfile, io, random

    resp = _fetch_with_retry(TRANCO_URL)
    if not resp:
        return 0
    try:
        z = zipfile.ZipFile(io.BytesIO(resp.content))
        csv_name = z.namelist()[0]
        lines = z.read(csv_name).decode('utf-8', errors='replace').splitlines()
    except Exception as e:
        logger.error(f"Tranco ZIP parse error: {e}")
        return 0

    sample = random.sample(lines, min(MAX_TRANCO_SAFE, len(lines)))
    stored = 0
    for line in sample:
        parts = line.split(',')
        if len(parts) < 2:
            continue
        domain = parts[1].strip()
        url = f"https://{domain}"
        features = _extract_features(url)
        if _store_sample(url, label=0, source='tranco', features=features):
            stored += 1

    logger.info(f"Tranco: stored {stored} new safe samples")
    return stored


def run_all_feeds() -> dict:
    """Run all feed ingestors. Returns summary stats."""
    _ensure_db()
    results = {
        'phishtank': 0,
        'openphish':  0,
        'urlhaus':    0,
        'tranco':     0,
        'total_new':  0,
        'timestamp':  datetime.now(timezone.utc).isoformat(),
    }
    for name, fn in [
        ('phishtank', ingest_phishtank),
        ('openphish',  ingest_openphish),
        ('urlhaus',    ingest_urlhaus),
        ('tranco',     ingest_tranco_safe),
    ]:
        try:
            results[name] = fn()
        except Exception as e:
            logger.error(f"Feed {name} failed: {e}")
    results['total_new'] = sum(v for k, v in results.items()
                               if k not in ('total_new', 'timestamp'))
    logger.info(f"Feed ingestion complete: {results}")
    return results


def get_db_stats() -> dict:
    """Return statistics about the training sample database."""
    _ensure_db()
    try:
        with sqlite3.connect(DB_PATH) as conn:
            total    = conn.execute("SELECT COUNT(*) FROM training_samples").fetchone()[0]
            phishing = conn.execute("SELECT COUNT(*) FROM training_samples WHERE label=1").fetchone()[0]
            safe     = conn.execute("SELECT COUNT(*) FROM training_samples WHERE label=0").fetchone()[0]
            unused   = conn.execute("SELECT COUNT(*) FROM training_samples WHERE used_in_training=0").fetchone()[0]
            by_src   = conn.execute(
                "SELECT source, COUNT(*) FROM training_samples GROUP BY source"
            ).fetchall()
        return {
            'total': total,
            'phishing': phishing,
            'safe': safe,
            'unused_for_training': unused,
            'by_source': dict(by_src),
        }
    except Exception as e:
        return {'error': str(e)}


# ── Celery task ────────────────────────────────────────────────────────────────

def register_celery_task(celery_app):
    """Register the ingestion task with the Celery app. Call from app factory."""
    @celery_app.task(name='dataops.ingest_feeds', bind=False)
    def ingest_feeds_task():
        return run_all_feeds()

    return ingest_feeds_task


# ── Flask blueprint (stats endpoint) ──────────────────────────────────────────

def create_dataops_blueprint():
    from flask import Blueprint, jsonify
    from flask_jwt_extended import jwt_required

    bp = Blueprint('dataops', __name__, url_prefix='/api/v1/dataops')

    @bp.route('/status', methods=['GET'])
    @jwt_required()
    def feed_status():
        return jsonify(get_db_stats()), 200

    @bp.route('/ingest', methods=['POST'])
    @jwt_required()
    def trigger_ingest():
        """Manually trigger feed ingestion (admin only)."""
        from flask_jwt_extended import get_jwt_identity
        from app.models.user import User
        from app import db
        user_id = get_jwt_identity()
        user = db.session.get(User, user_id)
        if not user or user.email not in ('test@aegis.com',):
            return jsonify({'error': 'Admin only'}), 403
        results = run_all_feeds()
        return jsonify(results), 200

    return bp
