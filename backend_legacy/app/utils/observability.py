import time
import uuid
from typing import Any


def new_correlation_id(incoming_id: str | None = None) -> str:
    """Return existing X-Request-ID or generate a new UUID4 correlation ID."""
    cleaned = (incoming_id or '').strip()
    return cleaned[:64] if cleaned else str(uuid.uuid4())


def build_request_log(
    correlation_id: str,
    method: str,
    path: str,
    status_code: int,
    started_at: float,
) -> dict[str, Any]:
    """Build a structured observability log record with latency in milliseconds."""
    return {
        'correlation_id': correlation_id,
        'method': method,
        'path': path,
        'status_code': status_code,
        'latency_ms': round((time.perf_counter() - started_at) * 1000, 2),
    }
