import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.threat_intelligence.normalizer import normalize_intel_response


def test_normalize_intel_response_available():
    res = normalize_intel_response('VirusTotal', 'malicious', confidence=0.92, raw_summary='5/70 engines')
    assert res['provider'] == 'VirusTotal'
    assert res['verdict'] == 'malicious'
    assert res['available'] is True
    assert res['retrieved_at']


def test_normalize_intel_response_outage_returns_unknown():
    res = normalize_intel_response('GoogleSafeBrowsing', 'safe', available=False)
    assert res['verdict'] == 'unknown'
    assert res['confidence'] is None
    assert res['available'] is False
