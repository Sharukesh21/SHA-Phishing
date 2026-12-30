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
