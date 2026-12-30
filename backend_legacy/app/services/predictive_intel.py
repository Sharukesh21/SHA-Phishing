from datetime import datetime
from typing import Any
from app.feature_extractors.url_normalizer import detect_brand_impersonation
from app.services.redis_state import set_ephemeral_state, pop_ephemeral_state


def detect_early_signals(
    hostname: str,
    observed_at: datetime,
    cutoff_at: datetime,
) -> dict[str, Any]:
    """Detect early threat signals with strict temporal cutoff (never marks as confirmed malicious)."""
    if observed_at > cutoff_at:
        raise ValueError('Temporal leakage: observation timestamp exceeds cutoff')
    impersonation = detect_brand_impersonation(hostname)
    if impersonation:
        return {'classification': 'early_signal', 'reason': impersonation, 'confirmed_malicious': False}
    return {'classification': 'none', 'reason': None, 'confirmed_malicious': False}


def forecast_domain_risk(
    observations: list[tuple[datetime, float]],
    min_observations: int = 3,
) -> dict[str, Any]:
    """Forecast domain risk trend from chronological observations with minimum-data guard."""
    ordered = sorted(observations, key=lambda x: x[0])
    if len(ordered) < min_observations:
        return {'status': 'insufficient_data', 'forecast_score': None, 'confidence': 0.0}
    scores = [s for _, s in ordered]
    avg = sum(scores) / len(scores)
    delta = scores[-1] - scores[0]
    forecast = max(0.0, min(100.0, round(avg + 0.25 * delta, 2)))
    return {'status': 'ok', 'forecast_score': forecast, 'confidence': round(min(1.0, len(scores) / 10.0), 2)}


def compute_trend_slope(daily_counts: list[int]) -> float:
    """Compute simple linear trend slope over chronological daily counts."""
    n = len(daily_counts)
    if n < 2:
        return 0.0
    x_mean = (n - 1) / 2.0
    y_mean = sum(daily_counts) / n
    num = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(daily_counts))
    den = sum((i - x_mean) ** 2 for i in range(n))
    return round(num / den, 4) if den > 0 else 0.0


def prioritize_investigation(
    risk_score: float,
    confidence: float,
    has_early_signal: bool = False,
) -> dict[str, Any]:
    """Compute normalized [0, 100] analyst priority score without double-counting."""
    base = max(0.0, min(100.0, risk_score)) * max(0.0, min(1.0, confidence))
    bonus = 10.0 if has_early_signal else 0.0
    priority = round(min(100.0, base + bonus), 2)
    return {'priority_score': priority, 'has_early_signal': has_early_signal}


def should_emit_proactive_warning(tenant_key: str, indicator_key: str, ttl_seconds: int = 3600) -> bool:
    """Tenant-scoped alert deduplication using Redis/ephemeral TTL state."""
    key = f'warn:{tenant_key}:{indicator_key}'
    existing = pop_ephemeral_state(key)
    set_ephemeral_state(key, {'emitted': True}, ttl_seconds=ttl_seconds)
    return existing is None
