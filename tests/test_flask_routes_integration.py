import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('JWT_SECRET_KEY', 'test-jwt-secret-key')
os.environ.setdefault('ADMIN_EMAIL', 'admin@example.com')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')

from app import create_app


def test_registered_blueprints_and_auth_guards():
    app = create_app('testing')
    client = app.test_client()

    health = client.get('/api/reports/health')
    assert health.status_code == 200

    tg = client.get('/api/v1/threat-graph/search')
    assert tg.status_code == 401

    br = client.post('/api/browser/check-url', json={'url': 'https://example.com'})
    assert br.status_code == 401
