import json
import os
import time
from typing import Any

_LOCAL_STORE: dict[str, tuple[float, str]] = {}


def _get_redis_client():
    redis_url = os.environ.get('REDIS_URL', '')
    if not redis_url.startswith('redis'):
        return None
    try:
        import redis
        return redis.from_url(redis_url, decode_responses=True, socket_connect_timeout=2)
    except Exception:
        return None


def set_ephemeral_state(key: str, payload: dict[str, Any], ttl_seconds: int = 600) -> None:
    """Store JSON state in Redis with TTL, falling back to local memory if Redis is unavailable."""
    serialized = json.dumps(payload)
    client = _get_redis_client()
    if client is not None:
        try:
            client.setex(key, ttl_seconds, serialized)
            return
        except Exception:
            pass
    _LOCAL_STORE[key] = (time.time() + ttl_seconds, serialized)


def pop_ephemeral_state(key: str) -> dict[str, Any] | None:
    """Atomically retrieve and delete ephemeral state, returning None if missing or expired."""
    client = _get_redis_client()
    if client is not None:
        try:
            raw = client.getdel(key)
            return json.loads(raw) if raw else None
        except Exception:
            pass
    entry = _LOCAL_STORE.pop(key, None)
    if not entry or entry[0] < time.time():
        return None
    return json.loads(entry[1])
