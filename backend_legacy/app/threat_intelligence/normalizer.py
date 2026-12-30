from datetime import datetime, timezone
from typing import Any, Literal

IntelVerdict = Literal['malicious', 'suspicious', 'safe', 'unknown']


def normalize_intel_response(
    provider: str,
    verdict: IntelVerdict,
    confidence: float | None = None,
    raw_summary: str = '',
    available: bool = True,
) -> dict[str, Any]:
    """Normalize external threat-intelligence provider responses with provenance."""
    return {
        'provider': provider,
        'verdict': verdict if available else 'unknown',
        'confidence': confidence if available else None,
        'summary': raw_summary if available else f'{provider} unavailable',
        'available': available,
        'retrieved_at': datetime.now(timezone.utc).isoformat(),
    }


def aggregate_intel_verdicts(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Resolve conflicting multi-source intel verdicts (malicious > suspicious > safe > unknown)."""
    available = [r for r in results if r.get('available')]
    if not available:
        return {'verdict': 'unknown', 'sources_checked': len(results), 'sources_available': 0}

    verdicts = {r.get('verdict') for r in available}
    if 'malicious' in verdicts:
        final = 'malicious'
    elif 'suspicious' in verdicts:
        final = 'suspicious'
    elif 'safe' in verdicts:
        final = 'safe'
    else:
        final = 'unknown'

    return {
        'verdict': final,
        'sources_checked': len(results),
        'sources_available': len(available),
    }
