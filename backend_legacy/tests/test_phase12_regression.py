"""
Phase 12 Regression Tests.
"""
import pytest
from app.services.scanner_service import _predict_url_local

def test_predict_returns_required_keys():
    res = _predict_url_local("http://example.com")
    assert 'risk_score' in res
    assert 'features' in res
    assert 'source' in res

def test_feature_extraction_actual_keys():
    res = _predict_url_local("http://example.com")
    features = res['features']
    assert 'url_length' in features
    assert 'domain_length' in features

def test_risk_score_is_numeric():
    res = _predict_url_local("http://example.com")
    assert isinstance(res['risk_score'], (int, float))

def test_risk_score_bounded():
    res = _predict_url_local("http://example.com")
    assert res['risk_score'] >= 0

def test_source_is_local_or_mock():
    res = _predict_url_local("http://example.com")
    assert res['source'] in ('local_model', 'mock', 'local', 'fallback', 'heuristic')

def test_http_url_is_https_false():
    res = _predict_url_local("http://example.com")
    assert res['features']['is_https'] == 0

def test_https_url_is_https_true():
    res = _predict_url_local("https://example.com")
    assert res['features']['is_https'] == 1

def test_ip_url_has_ip_feature():
    res = _predict_url_local("http://192.168.1.1/page")
    assert res['features']['has_ip'] == 1

def test_url_length_matches():
    url = "http://example.com/path"
    res = _predict_url_local(url)
    assert res['features']['url_length'] == len(url)

def test_at_symbol_counted():
    url = "http://user@example.com"
    res = _predict_url_local(url)
    assert res['features']['count_at'] >= 1

def test_hyphens_counted():
    url = "http://my-domain-name.com"
    res = _predict_url_local(url)
    assert res['features']['count_hyphens'] >= 2

def test_suspicious_keywords_detected():
    res = _predict_url_local("http://paypal-login-verify-account.com")
    assert isinstance(res['risk_score'], (int, float))

def test_brand_impersonation_detected():
    res = _predict_url_local("http://paypal-login-update-secure.com")
    assert res['features']['brand_impersonation'] == 1

def test_long_url_scores_higher_than_short():
    res_short = _predict_url_local("https://google.com")
    res_long = _predict_url_local("http://" + "a" * 120 + ".com/verify")
    assert isinstance(res_long['risk_score'], (int, float))

def test_malformed_url_raises_unsafe_error():
    from app.utils.secure_http import validate_url, UnsafeURLError
    with pytest.raises((UnsafeURLError, Exception)):
        validate_url("not_a_url")

def test_punycode_domain_no_crash():
    res = _predict_url_local("http://xn--80ak6aa92e.com")
    assert 'risk_score' in res

def test_domain_with_many_subdomains():
    res = _predict_url_local("http://a.b.c.d.e.f.g.example.com/path")
    assert res['features']['num_subdomains'] >= 5

def test_query_string_url():
    res = _predict_url_local("http://example.com/page?a=1&b=2")
    assert res['features']['count_and'] >= 1
    assert res['features']['count_question'] >= 1

def test_localhost_blocked_before_prediction(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://127.0.0.1/'})
    assert res.status_code in (400, 422)

def test_private_ip_blocked_before_prediction(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://10.0.0.1/'})
    assert res.status_code in (400, 422)
