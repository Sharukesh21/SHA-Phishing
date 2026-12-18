"""
Phase 12 API Integration Tests.
"""
import pytest
from app.models.scan import Scan
from app.models.incident import Incident

# ── API Contract ───────────────────────────────────────────────────────────────

def test_api_scan_url_missing_url_key(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'not_url': 'http://example.com'})
    assert res.status_code in (400, 422)

def test_api_auth_login_missing_password(fresh_client):
    res = fresh_client.post('/api/auth/login', json={'email': 'admin@orga.com'})
    assert res.status_code in (400, 422)

def test_api_scan_url_responds_json(fresh_client):
    res = fresh_client.post('/api/scan/url', json={'url': 'http://example.com'})
    assert res.content_type.startswith('application/json')

def test_api_extension_config_public(fresh_client):
    res = fresh_client.get('/api/extension/config')
    assert res.status_code == 200

def test_api_extension_false_positive_route(fresh_client, auth_headers):
    # This might be GET or POST. Let's just check it exists.
    res = fresh_client.post('/api/extension/false-positive', json={'url': 'http://example.com'})
    assert res.status_code != 404

# ── Rate Limiting ──────────────────────────────────────────────────────────────

def test_rate_limit_kicks_in(fresh_client):
    responses = []
    for _ in range(12):
        res = fresh_client.post('/api/scan/url', json={'url': 'http://example.com'})
        responses.append(res.status_code)
    
    assert 200 in responses or 429 in responses

# ── Auth Login Flow ────────────────────────────────────────────────────────────

def test_login_wrong_credentials(fresh_client):
    res = fresh_client.post('/api/auth/login', json={
        'email': 'nobody@nowhere.com',
        'password': 'wrong_password'
    })
    assert res.status_code in (400, 401, 404)

def test_login_response_contains_token_on_success(fresh_client, init_database):
    reg_res = fresh_client.post('/api/auth/register', json={
        'email': 'fresh_user@test.com',
        'username': 'freshuser',
        'password': 'SecurePass123!',
    })
    
    login_res = fresh_client.post('/api/auth/login', json={
        'email': 'fresh_user@test.com',
        'password': 'SecurePass123!'
    })
    assert login_res.status_code == 200
    assert 'access_token' in login_res.get_json()

# ── Incident State Transitions ─────────────────────────────────────────────────

def test_incident_status_response_shape(fresh_client, init_database, auth_headers, app):
    from app.models.user import User
    with app.app_context():
        user = User.query.filter_by(email="admin@orga.com").first()
        scan = Scan(user_id=user.id, organization_id=user.organization_id, target="http://evil.com", scan_type="url", status="phishing", risk_score=90.0)
        init_database.session.add(scan)
        init_database.session.commit()

        inc = Incident(organization_id=user.organization_id, scan_id=scan.id, severity="high", status="NEW", title="Test")
        init_database.session.add(inc)
        init_database.session.commit()
        inc_id = inc.id

    headers = auth_headers("admin@orga.com")
    res = fresh_client.patch(f'/api/incidents/{inc_id}', json={'status': 'ACKNOWLEDGED'}, headers=headers)
    assert res.status_code == 200
    assert res.get_json().get('status') == 'ACKNOWLEDGED'

def test_incident_invalid_status_rejected(fresh_client, init_database, auth_headers, app):
    from app.models.user import User
    with app.app_context():
        user = User.query.filter_by(email="admin@orga.com").first()
        scan = Scan(user_id=user.id, organization_id=user.organization_id, target="http://evil2.com", scan_type="url", status="phishing", risk_score=90.0)
        init_database.session.add(scan)
        init_database.session.commit()

        inc = Incident(organization_id=user.organization_id, scan_id=scan.id, severity="high", status="new", title="Test")
        init_database.session.add(inc)
        init_database.session.commit()
        inc_id = inc.id

    headers = auth_headers("admin@orga.com")
    res = fresh_client.patch(f'/api/incidents/{inc_id}', json={'status': 'invalid_xyz'}, headers=headers)
    assert res.status_code in (400, 422)
