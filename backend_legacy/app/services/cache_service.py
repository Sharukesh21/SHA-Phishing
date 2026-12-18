"""
cache_service.py — Redis cache wrapper for Aegis scan results.

Implements per-source TTLs as recommended in the production feedback:
  - ML predictions:       7 days  (they don't change unless retrained)
  - VirusTotal results:   24 hours
  - Google Safe Browsing: 1 hour  (threats appear/disappear quickly)
  - API failures:         5 minutes (retry failed APIs after short wait)

Degrades gracefully if Redis is unavailable — the app continues working,
it just runs the full scan pipeline instead.
"""
import hashlib
import json
import logging
import time
from typing import Optional, Any

logger = logging.getLogger(__name__)


def _make_key(prefix: str, url: str) -> str:
    """Generate a cache key using SHA-256 of the lowercased URL."""
    url_hash = hashlib.sha256(url.lower().strip().encode()).hexdigest()
    return f"sha:{prefix}:{url_hash}"


class CacheService:
    def __init__(self):
        self._redis = None
        self._available = False

    def _get_redis(self):
        """Lazily initialise the Redis connection."""
        if self._redis is None:
            try:
                import redis as redis_lib
                from flask import current_app
                url = current_app.config.get('REDIS_URL', 'redis://localhost:6379/0')
                self._redis = redis_lib.from_url(url, socket_connect_timeout=2, socket_timeout=2)
                self._redis.ping()
                self._available = True
                logger.info("Redis connection established", extra={"event": "redis_connect"})
            except Exception as e:
                self._available = False
                logger.warning(
                    "Redis unavailable — caching disabled. Running without cache.",
                    extra={"event": "redis_unavailable", "error": str(e)}
                )
        return self._redis if self._available else None

    # ── ML Prediction Cache ────────────────────────────────────────────────────

    def get_ml_prediction(self, url: str) -> Optional[float]:
        """Return cached ML risk score or None if not cached."""
        r = self._get_redis()
        if not r:
            return None
        try:
            key = _make_key("ml", url)
            val = r.get(key)
            if val:
                logger.debug("ML cache hit", extra={"event": "cache_hit", "layer": "ml"})
                return float(val)
        except Exception as e:
            logger.warning("Redis get failed", extra={"event": "redis_error", "error": str(e)})
        return None

    def set_ml_prediction(self, url: str, score: float, ttl: int) -> None:
        r = self._get_redis()
        if not r:
            return
        try:
            r.setex(_make_key("ml", url), ttl, str(score))
        except Exception as e:
            logger.warning("Redis set failed", extra={"event": "redis_error", "error": str(e)})

    # ── VirusTotal Cache ───────────────────────────────────────────────────────

    def get_vt_result(self, url: str) -> Optional[dict]:
        return self._get_json(_make_key("vt", url))

    def set_vt_result(self, url: str, result: dict, ttl: int) -> None:
        self._set_json(_make_key("vt", url), result, ttl)

    # ── Google Safe Browsing Cache ─────────────────────────────────────────────

    def get_gsb_result(self, url: str) -> Optional[dict]:
        return self._get_json(_make_key("gsb", url))

    def set_gsb_result(self, url: str, result: dict, ttl: int) -> None:
        self._set_json(_make_key("gsb", url), result, ttl)

    # ── Full Scan Result Cache (for fast repeated user scans) ─────────────────

    def get_scan_result(self, url: str) -> Optional[dict]:
        return self._get_json(_make_key("scan", url))

    def set_scan_result(self, url: str, result: dict, ttl: int) -> None:
        self._set_json(_make_key("scan", url), result, ttl)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_json(self, key: str) -> Optional[dict]:
        r = self._get_redis()
        if not r:
            return None
        try:
            val = r.get(key)
            if val:
                return json.loads(val)
        except Exception as e:
            logger.warning("Redis get_json failed", extra={"event": "redis_error", "error": str(e)})
        return None

    def _set_json(self, key: str, value: dict, ttl: int) -> None:
        r = self._get_redis()
        if not r:
            return
        try:
            r.setex(key, ttl, json.dumps(value, default=str))
        except Exception as e:
            logger.warning("Redis set_json failed", extra={"event": "redis_error", "error": str(e)})

    def is_available(self) -> bool:
        """Check if Redis is reachable (used by /ready endpoint)."""
        r = self._get_redis()
        if not r:
            return False
        try:
            r.ping()
            return True
        except Exception:
            return False


# Singleton — initialised once per worker process
cache_service = CacheService()
