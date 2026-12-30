import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('JWT_SECRET_KEY', 'test-jwt-secret-key')
os.environ.setdefault('ADMIN_EMAIL', 'admin@example.com')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')

from app import create_app, db
from app.models.user import User
from app.services.email_forensics import analyze_raw_email
from flask_jwt_extended import create_access_token


def test_browser_check_url_flags_brand_impersonation():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        u = User(username='c5', email='c5@example.com', password_hash='x')
        db.session.add(u)
        db.session.commit()
        tok = create_access_token(identity=str(u.id))

    client = app.test_client()
    res = client.post(
        '/api/browser/check-url',
        json={'url': 'https://paypa1-verify.example.com/login'},
        headers={'Authorization': f'Bearer {tok}'},
    )
    assert res.status_code == 200
    body = res.get_json()
    assert body['risk_level'] == 'suspicious'
    assert any('paypal' in i.lower() for i in body['indicators'])


def test_email_forensics_flags_brand_impersonation_url():
    raw = (
        b"From: Support <support@example.com>\r\n"
        b"Subject: Verify\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
        b"Click https://g00gle-security.example.com/auth\r\n"
    )
    res = analyze_raw_email(raw)
    assert any('google' in ind.lower() for f in res['url_findings'] for ind in f['indicators'])
