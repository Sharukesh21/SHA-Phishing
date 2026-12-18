"""
tests/test_api.py — Integration tests for the AEGIS API.
Covers: auth, tiered rate limits, scanner endpoints, reports, blocklist.
"""
import json
import pytest
from app import create_app, db
from app.models.user import User


@pytest.fixture
def app():
    """Create application for the tests."""
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    """Register a user, log in, and return authorization headers."""
    # Register
    res = client.post('/api/auth/register', json={
        'username': 'testuser',
        'email': 'test@example.com',
        'password': 'Password123!',
    })
    assert res.status_code in (200, 201), f"Register failed: {res.data}"

    # Login
    res = client.post('/api/auth/login', json={
        'email': 'test@example.com',
        'password': 'Password123!',
    })
    assert res.status_code == 200, f"Login failed: {res.data}"
    token = res.get_json()['access_token']
    return {'Authorization': f'Bearer {token}'}


# ── Auth Tests ─────────────────────────────────────────────────────────────────
class TestAuth:
    def test_health(self, client):
        res = client.get('/api/reports/health')
        assert res.status_code == 200
        assert res.get_json()['status'] == 'healthy'

    def test_register_and_login(self, client):
        res = client.post('/api/auth/register', json={
            'username': 'newuser',
            'email': 'newuser@test.com',
            'password': 'Secure123!',
        })
        assert res.status_code in (200, 201)

        res = client.post('/api/auth/login', json={
            'email': 'newuser@test.com',
            'password': 'Secure123!',
        })
        assert res.status_code == 200
        data = res.get_json()
        assert 'access_token' in data

    def test_login_wrong_password(self, client):
        client.post('/api/auth/register', json={
            'username': 'user2', 'email': 'u2@test.com', 'password': 'Good123!'
        })
        res = client.post('/api/auth/login', json={
            'email': 'u2@test.com', 'password': 'wrong'
        })
        assert res.status_code in (400, 401)

    def test_protected_route_without_token(self, client):
        res = client.get('/api/reports/stats')
        assert res.status_code in (401, 422)

    def test_me_endpoint(self, client, auth_headers):
        res = client.get('/api/auth/me', headers=auth_headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data['email'] == 'test@example.com'
        assert data['tier'] == 'free'  # Default tier


# ── Tier System Tests ─────────────────────────────────────────────────────────
class TestTierSystem:
    def test_new_user_defaults_to_free(self, client, auth_headers):
        res = client.get('/api/auth/me', headers=auth_headers)
        assert res.get_json()['tier'] == 'free'

    def test_tier_in_user_model(self, app):
        with app.app_context():
            user = User(username='tiertest', email='tier@test.com', tier='premium')
            db.session.add(user)
            db.session.commit()
            found = User.query.filter_by(email='tier@test.com').first()
            assert found.tier == 'premium'
            assert found.to_dict()['tier'] == 'premium'


# ── Scanner Tests ──────────────────────────────────────────────────────────────
class TestScanner:
    def test_scan_url_missing_param(self, client, auth_headers):
        res = client.post('/api/scan/url', json={}, headers=auth_headers)
        assert res.status_code == 400

    def test_scan_url_invalid_scheme(self, client, auth_headers):
        res = client.post('/api/scan/url',
                          json={'url': 'ftp://evil.com'},
                          headers=auth_headers)
        assert res.status_code == 400

    def test_scan_url_valid_request(self, client, auth_headers):
        """Sync scan should return a result (ML service may be offline - that's OK)."""
        res = client.post('/api/scan/url',
                          json={'url': 'http://example.com'},
                          headers=auth_headers)
        # Accept 200 (sync), 202 (async/celery), or 503 (ML service offline)
        assert res.status_code in (200, 202, 503)

    def test_scan_email_missing_param(self, client, auth_headers):
        res = client.post('/api/scan/email', json={}, headers=auth_headers)
        assert res.status_code == 400

    def test_scan_email_too_large(self, client, auth_headers):
        res = client.post('/api/scan/email',
                          json={'content': 'x' * 60000},
                          headers=auth_headers)
        assert res.status_code == 400


# ── Reports Tests ──────────────────────────────────────────────────────────────
class TestReports:
    def test_stats_empty(self, client, auth_headers):
        res = client.get('/api/reports/stats', headers=auth_headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data['total_scans'] == 0
        assert data['threats_blocked'] == 0
        assert data['safe_urls'] == 0

    def test_history_empty(self, client, auth_headers):
        res = client.get('/api/reports/history', headers=auth_headers)
        assert res.status_code == 200
        assert res.get_json() == []

    def test_blocklist_empty(self, client, auth_headers):
        res = client.get('/api/reports/blocklist', headers=auth_headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data['count'] == 0
        assert data['domains'] == []

    def test_timeline_has_7_days(self, client, auth_headers):
        res = client.get('/api/reports/timeline', headers=auth_headers)
        assert res.status_code == 200
        data = res.get_json()
        assert len(data['labels']) == 7
        assert len(data['safe']) == 7
        assert len(data['threats']) == 7

    def test_csv_export(self, client, auth_headers):
        res = client.get('/api/reports/csv', headers=auth_headers)
        assert res.status_code == 200
        assert 'text/csv' in res.content_type
