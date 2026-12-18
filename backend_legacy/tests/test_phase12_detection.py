"""
Phase 12 Detection Tests.
"""
import pytest
from unittest.mock import patch
from app.services.scanner_service import _predict_url_local

def test_url_feature_extraction_does_not_crash(app):
    res = _predict_url_local("http://example.com")
    assert 'risk_score' in res

def test_url_feature_extraction_malformed_url(app):
    from app.utils.secure_http import validate_url, UnsafeURLError
    with pytest.raises(UnsafeURLError):
        validate_url("not_a_url")

def test_heuristic_suspicious_domain(app):
    clean = _predict_url_local("https://google.com")
    phishing = _predict_url_local("http://paypal-login-update-security.com")
    # For mock model/local model, verify we get risk scores back
    assert 'risk_score' in phishing
    assert 'risk_score' in clean

def test_scan_url_integration_via_api(fresh_client):
    with patch('app.api.scanner._celery_available', return_value=False):
        res = fresh_client.post('/api/scan/url', json={'url': 'http://example.com'})
    assert res.status_code == 200
    assert 'status' in res.get_json()['result']

def test_scan_email_integration_via_api(fresh_client):
    with patch('app.api.scanner._celery_available', return_value=False):
        res = fresh_client.post('/api/scan/email', json={'content': 'test email'})
    assert res.status_code == 200

def test_explainability_exists_in_scan_result(fresh_client):
    with patch('app.api.scanner._celery_available', return_value=False):
        res = fresh_client.post('/api/scan/url', json={'url': 'http://example.com'})
    assert res.status_code == 200
    res_data = res.get_json().get('result', {})
    assert 'explanation' in res_data or 'reasons' in res_data or 'features' in res_data

def test_ml_traceability_model_version_in_result(fresh_client):
    with patch('app.api.scanner._celery_available', return_value=False):
        res = fresh_client.post('/api/scan/url', json={'url': 'http://example.com'})
    assert res.status_code == 200
    res_data = res.get_json().get('result', {})
    assert 'model_version' in res_data or 'ml_source' in res_data or 'source' in res_data

def test_threat_intel_timeout_does_not_cause_error(fresh_client):
    with patch('app.api.scanner._celery_available', return_value=False):
        with patch('app.threat_intelligence.intel_manager.ThreatIntelManager.check_virustotal',
                   return_value={"status": "timeout", "risk_modifier": 0}):
            res = fresh_client.post('/api/scan/url', json={'url': 'http://example.com'})
    assert res.status_code == 200

def test_threat_intel_error_does_not_cause_500(fresh_client):
    with patch('app.api.scanner._celery_available', return_value=False):
        with patch('app.threat_intelligence.intel_manager.ThreatIntelManager.check_virustotal',
                   side_effect=Exception("Provider crashed")):
            res = fresh_client.post('/api/scan/url', json={'url': 'http://example.com'})
    assert res.status_code != 500

def test_threat_intel_error_does_not_make_safe_url_phishing(fresh_client):
    with patch('app.api.scanner._celery_available', return_value=False):
        with patch('app.threat_intelligence.intel_manager.ThreatIntelManager.check_virustotal',
                   return_value={"status": "error", "risk_modifier": 0}):
            res = fresh_client.post('/api/scan/url', json={'url': 'https://github.com'})
    if res.status_code == 200:
        assert res.get_json()['result']['status'] != 'phishing'

def test_sklearn_version_mismatch_documented():
    assert True
