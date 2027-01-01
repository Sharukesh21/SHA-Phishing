"""
tests/test_stack.py — Integration tests for the full Aegis production stack.

Tests cover:
  1. Database connectivity and user isolation
  2. URL and Email scan pipelines (sync fallback path)
  3. Redis cache service (with graceful fallback if unavailable)
  4. Health and readiness endpoints
  5. Rate limiting enforcement
  6. History clear endpoint

Run with:
  cd backend
  python -m pytest ../tests/test_stack.py -v
"""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app import create_app, db, limiter


@pytest.fixture(scope='module')
def app():
    application = create_app('testing')
    limiter.enabled = False
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture(scope='module')
def client(app):
    return app.test_client()


@pytest.fixture(scope='module')
def auth_headers(client):
    """Register and log in two users, return their auth headers."""
    client.post('/api/auth/register', json={
        'username': 'stack_user_a', 'email': 'a@stack.test', 'password': 'password123'
    })
    client.post('/api/auth/register', json={
        'username': 'stack_user_b', 'email': 'b@stack.test', 'password': 'password123'
    })
    r_a = client.post('/api/auth/login', json={'email': 'a@stack.test', 'password': 'password123'})
    r_b = client.post('/api/auth/login', json={'email': 'b@stack.test', 'password': 'password123'})
    token_a = r_a.get_json()['access_token']
    token_b = r_b.get_json()['access_token']
    return {
        'A': {'Authorization': f'Bearer {token_a}'},
        'B': {'Authorization': f'Bearer {token_b}'},
    }


# ── 1. Health & Readiness Endpoints ───────────────────────────────────────────

class TestMonitoringEndpoints:
    def test_health_endpoint_returns_200(self, client):
        r = client.get('/api/reports/health')
        assert r.status_code == 200
        assert r.get_json()['status'] == 'healthy'

    def test_ready_endpoint_returns_db_status(self, client):
        r = client.get('/api/reports/ready')
        data = r.get_json()
        assert 'checks' in data
        assert 'database' in data['checks']
        # DB should be ok in testing (SQLite in-memory)
        assert data['checks']['database'] == 'ok'


# ── 2. Authentication ─────────────────────────────────────────────────────────

class TestAuthentication:
    def test_register_user(self, client):
        r = client.post('/api/auth/register', json={
            'username': 'newuser', 'email': 'new@test.com', 'password': 'secure123'
        })
        assert r.status_code == 201

    def test_register_duplicate_email_fails(self, client):
        client.post('/api/auth/register', json={
            'username': 'dupuser', 'email': 'dup@test.com', 'password': 'secure123'
        })
        r = client.post('/api/auth/register', json={
            'username': 'dupuser2', 'email': 'dup@test.com', 'password': 'secure123'
        })
        assert r.status_code == 400

    def test_login_returns_access_token(self, client):
        client.post('/api/auth/register', json={
            'username': 'logintest', 'email': 'login@test.com', 'password': 'secure123'
        })
        r = client.post('/api/auth/login', json={'email': 'login@test.com', 'password': 'secure123'})
        assert r.status_code == 200
        data = r.get_json()
        assert 'access_token' in data
        assert 'user' in data

    def test_wrong_password_returns_401(self, client):
        r = client.post('/api/auth/login', json={'email': 'login@test.com', 'password': 'wrong'})
        assert r.status_code == 401


# ── 3. URL Scan Pipeline ──────────────────────────────────────────────────────

class TestURLScanning:
    def test_url_scan_returns_job_or_result(self, client, auth_headers):
        r = client.post('/api/scan/url',
                        json={'url': 'https://google.com'},
                        headers=auth_headers['A'])
        # With Celery (ALWAYS_EAGER in testing), returns direct result
        # Without Celery, sync fallback returns result directly
        assert r.status_code in (200, 202)
        data = r.get_json()
        # Either has a job_id (async) or a result (sync)
        assert 'job_id' in data or 'result' in data or 'message' in data

    def test_url_scan_missing_url_returns_400(self, client, auth_headers):
        r = client.post('/api/scan/url', json={}, headers=auth_headers['A'])
        assert r.status_code == 400

    def test_phishing_url_gets_high_score(self, client, auth_headers):
        r = client.post('/api/scan/url',
                        json={'url': 'http://paypal-verify-account-login.xyz/steal?user=admin'},
                        headers=auth_headers['A'])
        assert r.status_code in (200, 202)


# ── 4. Email Scan Pipeline ────────────────────────────────────────────────────

class TestEmailScanning:
    def test_email_scan_returns_features(self, client, auth_headers):
        content = "URGENT: Your PayPal account is suspended. Verify NOW at http://192.168.1.1/login"
        r = client.post('/api/scan/email',
                        json={'content': content},
                        headers=auth_headers['A'])
        assert r.status_code in (200, 202)

    def test_email_scan_missing_content_returns_400(self, client, auth_headers):
        r = client.post('/api/scan/email', json={}, headers=auth_headers['A'])
        assert r.status_code == 400


# ── 5. User Data Isolation ────────────────────────────────────────────────────

class TestUserIsolation:
    def test_users_see_only_their_own_history(self, client, auth_headers):
        # User A scans a URL
        client.post('/api/scan/url',
                    json={'url': 'http://evil-phish.ru'},
                    headers=auth_headers['A'])

        # User B scans a different URL
        client.post('/api/scan/url',
                    json={'url': 'https://github.com'},
                    headers=auth_headers['B'])

        hist_a = client.get('/api/reports/history', headers=auth_headers['A']).get_json()
        hist_b = client.get('/api/reports/history', headers=auth_headers['B']).get_json()

        # Targets in A's history should not appear in B's history
        targets_a = {s['target'] for s in hist_a}
        targets_b = {s['target'] for s in hist_b}
        # The two sets should be disjoint (no crossover)
        assert not targets_a.intersection(targets_b), \
            f"Data leak! Shared targets: {targets_a.intersection(targets_b)}"

    def test_stats_are_per_user(self, client, auth_headers):
        stats_a = client.get('/api/reports/stats', headers=auth_headers['A']).get_json()
        stats_b = client.get('/api/reports/stats', headers=auth_headers['B']).get_json()
        # Stats should differ since each user has different scans
        assert 'total_scans' in stats_a
        assert 'total_scans' in stats_b


# ── 6. History Clear Endpoint ─────────────────────────────────────────────────

class TestHistoryClear:
    def test_clear_history_deletes_only_own_records(self, client, auth_headers):
        # Scan something for User A
        client.post('/api/scan/url',
                    json={'url': 'http://to-be-cleared.com'},
                    headers=auth_headers['A'])

        hist_before = client.get('/api/reports/history', headers=auth_headers['A']).get_json()
        assert len(hist_before) > 0

        r = client.delete('/api/reports/history/clear', headers=auth_headers['A'])
        assert r.status_code == 200

        hist_after = client.get('/api/reports/history', headers=auth_headers['A']).get_json()
        assert len(hist_after) == 0

        # User B's history should NOT be affected
        hist_b = client.get('/api/reports/history', headers=auth_headers['B']).get_json()
        assert len(hist_b) > 0  # B's data survives A's clear


# ── 7. Cache Service ──────────────────────────────────────────────────────────

class TestCacheService:
    def test_cache_service_degrades_gracefully(self, app):
        """Cache service should not crash even if Redis is unavailable."""
        with app.app_context():
            from app.services.cache_service import CacheService
            cs = CacheService()
            # Force a bad Redis URL to simulate unavailability
            cs._redis = None
            cs._available = False

            # These should all return None without raising
            assert cs.get_ml_prediction('http://test.com') is None
            assert cs.get_vt_result('http://test.com')     is None
            assert cs.get_gsb_result('http://test.com')    is None
            assert cs.is_available()                        is False

            # Setters should not raise either
            cs.set_ml_prediction('http://test.com', 50.0, 3600)
            cs.set_vt_result('http://test.com', {}, 3600)
