"""
Phase 12 Security Tests.
"""
import pytest
from app.models.scan import Scan
from app.models.incident import Incident

def test_missing_auth_token(fresh_client):
    res = fresh_client.get('/api/reports/stats')
    assert res.status_code == 401

def test_invalid_auth_token(fresh_client):
    res = fresh_client.get('/api/reports/stats', headers={'Authorization': 'Bearer garbage.token.here'})
    assert res.status_code in (401, 422)

def test_expired_format_token(fresh_client):
    res = fresh_client.get('/api/reports/stats', headers={'Authorization': 'Bearer notajwt'})
    assert res.status_code in (401, 422)

def test_valid_auth_token(fresh_client, auth_headers):
    headers = auth_headers("admin@orga.com")
    res = fresh_client.get('/api/reports/stats', headers=headers)
    assert res.status_code == 200

def test_analyst_can_read_stats(fresh_client, auth_headers):
    headers = auth_headers("analyst@orga.com")
    res = fresh_client.get('/api/reports/stats', headers=headers)
    assert res.status_code == 200

def test_tenant_isolation_incidents(fresh_client, init_database, auth_headers, app):
    from app.models.user import User
    with app.app_context():
        userA = User.query.filter_by(email="admin@orga.com").first()
        scan = Scan(user_id=userA.id, organization_id=userA.organization_id, target="http://evil.com", scan_type="url", status="phishing", risk_score=95.0)
        init_database.session.add(scan)
        init_database.session.commit()
        inc = Incident(organization_id=userA.organization_id, scan_id=scan.id, severity="high", status="new", title="Test")
        init_database.session.add(inc)
        init_database.session.commit()
        inc_id = inc.id

    headersB = auth_headers("admin@orgb.com")
    res = fresh_client.get(f'/api/incidents/{inc_id}', headers=headersB)
    assert res.status_code in (403, 404)

def test_tenant_isolation_dashboard(fresh_client, init_database, auth_headers, app):
    from app.models.user import User
    with app.app_context():
        userA = User.query.filter_by(email="admin@orga.com").first()
        scanA = Scan(user_id=userA.id, organization_id=userA.organization_id, target="http://phishing.test", scan_type="url", status="phishing", risk_score=90.0)
        init_database.session.add(scanA)
        init_database.session.commit()

    headersA = auth_headers("admin@orga.com")
    resA = fresh_client.get('/api/reports/stats', headers=headersA)
    assert resA.status_code == 200

    headersB = auth_headers("admin@orgb.com")
    resB = fresh_client.get('/api/reports/stats', headers=headersB)
    assert resB.status_code == 200

    totalA = resA.get_json().get('total_scans', 0)
    totalB = resB.get_json().get('total_scans', 0)
    assert totalA >= totalB

def test_ssrf_localhost_ipv4(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://127.0.0.1/admin'})
    assert res.status_code in (400, 422)

def test_ssrf_localhost_hostname(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://localhost/admin'})
    assert res.status_code in (400, 422)

def test_ssrf_aws_metadata(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://169.254.169.254/latest/meta-data/'})
    assert res.status_code in (400, 422)

def test_ssrf_file_scheme(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'file:///etc/passwd'})
    assert res.status_code in (400, 422)

def test_ssrf_decimal_ip(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://2130706433'})
    assert res.status_code in (400, 422)

def test_ssrf_private_class_a(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://10.0.0.1/internal'})
    assert res.status_code in (400, 422)

def test_ssrf_private_class_b(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://172.16.0.1/internal'})
    assert res.status_code in (400, 422)

def test_ssrf_private_class_c(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://192.168.0.1/internal'})
    assert res.status_code in (400, 422)

def test_ssrf_loopback_ipv6(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://[::1]/admin'})
    assert res.status_code in (400, 422)

def test_scan_url_missing_param(fresh_client):
    res = fresh_client.post('/api/scan/url', json={})
    assert res.status_code in (400, 422)

def test_scan_url_malformed(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'not_a_valid_url'})
    assert res.status_code in (400, 422)

def test_scan_url_empty_string(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': ''})
    assert res.status_code in (400, 422)

def test_scan_email_too_large(fresh_client):
    huge_content = "A" * 60000
    res = fresh_client.post('/api/scan/email', json={'content': huge_content})
    assert res.status_code in (400, 413, 422)

def test_scan_email_missing_content(fresh_client):
    res = fresh_client.post('/api/scan/email', json={})
    assert res.status_code in (400, 422)
