from datetime import datetime, timezone
from typing import Any
from app.services.rbac import has_permission


def score_feed_freshness(
    observed_at: datetime,
    ingested_at: datetime,
    now: datetime | None = None,
    max_age_hours: float = 24.0,
) -> dict[str, Any]:
    """Score OSINT feed freshness; reject future timestamps and mark stale records explicitly."""
    ref = now or datetime.now(timezone.utc)
    if observed_at > ref or ingested_at > ref:
        raise ValueError('Invalid future timestamp in threat feed')
    age_hours = (ref - observed_at).total_seconds() / 3600.0
    is_stale = age_hours > max_age_hours
    return {
        'status': 'stale' if is_stale else 'fresh',
        'age_hours': round(age_hours, 2),
        'observed_at': observed_at.isoformat(),
        'ingested_at': ingested_at.isoformat(),
    }


def classify_attack_technique(indicators: list[str]) -> list[dict[str, Any]]:
    """Map verified indicators to structured attack-technique identifiers."""
    techniques: list[dict[str, Any]] = []
    for ind in indicators:
        low = ind.lower()
        if 'brand impersonation' in low:
            techniques.append({'technique': 'brand_impersonation', 'evidence': ind, 'confidence': 0.8})
        elif 'embedded @' in low:
            techniques.append({'technique': 'credential_uri_trick', 'evidence': ind, 'confidence': 0.85})
        elif 'punycode' in low:
            techniques.append({'technique': 'punycode_idn', 'evidence': ind, 'confidence': 0.75})
        elif 'ip-based' in low:
            techniques.append({'technique': 'ip_host_obfuscation', 'evidence': ind, 'confidence': 0.8})
    return techniques


def cluster_campaign_indicators(
    indicators: list[dict[str, Any]],
    min_cluster_size: int = 2,
) -> dict[str, Any]:
    """Group indicators by shared domain/provenance without unsupported threat-actor attribution."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in indicators:
        key = str(item.get('domain') or item.get('provenance') or 'unknown').lower()
        groups.setdefault(key, []).append(item)

    clusters = [
        {'cluster_key': k, 'count': len(v), 'attribution_claimed': False}
        for k, v in groups.items()
        if len(v) >= min_cluster_size
    ]
    return {'clusters': clusters, 'attribution_claimed': False}


def validate_analyst_feedback(
    role: str,
    label: int,
    evidence: list[str],
) -> tuple[bool, str]:
    """Verify analyst RBAC permission and evidence before admitting feedback as training candidate."""
    if not has_permission(role, 'incident:manage'):
        return False, 'Unauthorized role for analyst feedback'
    if label not in (0, 1):
        return False, 'Invalid feedback label (must be 0 or 1)'
    if not evidence:
        return False, 'Supporting evidence is required'
    return True, 'ok'


def measure_defence_coverage(
    active_capabilities: list[str],
    total_capabilities: int,
    fresh_feeds: int,
    total_feeds: int,
) -> dict[str, Any]:
    """Measure detection capability coverage and feed freshness without fabricating effectiveness."""
    cap_cov = round((len(active_capabilities) / total_capabilities) * 100, 1) if total_capabilities > 0 else 0.0
    feed_fresh = round((fresh_feeds / total_feeds) * 100, 1) if total_feeds > 0 else 0.0
    return {
        'capability_coverage_pct': cap_cov,
        'feed_freshness_pct': feed_fresh,
        'active_capabilities': active_capabilities,
    }
