import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.feature_extractors.url_normalizer import detect_brand_impersonation
from app.threat_intelligence.normalizer import normalize_intel_response, aggregate_intel_verdicts


def test_brand_impersonation_detection():
    assert detect_brand_impersonation('paypa1-secure.example.com') == 'Potential brand impersonation (paypal)'
    assert detect_brand_impersonation('login.paypal.com') is None


def test_multi_source_intel_conflict_resolution():
    r1 = normalize_intel_response('VirusTotal', 'malicious', 0.9, available=True)
    r2 = normalize_intel_response('GoogleSafeBrowsing', 'safe', available=True)
    r3 = normalize_intel_response('URLhaus', 'safe', available=False)
    agg = aggregate_intel_verdicts([r1, r2, r3])
    assert agg['verdict'] == 'malicious'
    assert agg['sources_available'] == 2
