import io
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('JWT_SECRET_KEY', 'test-jwt-secret-key')
os.environ.setdefault('ADMIN_EMAIL', 'admin@example.com')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')

from app import create_app, db
from app.models.user import User
from app.services.threat_correlator import correlate_url_scan
from flask_jwt_extended import create_access_token


def test_phases_13_17_19_e2e():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        u = User(username='e2e', email='e2e@example.com', password_hash='x', organization_id=77)
        db.session.add(u)
        db.session.commit()
        corr = correlate_url_scan('https://phish.example.com/login', u.id, u.organization_id)
        assert corr['correlated'] is True
        tok = create_access_token(identity=str(u.id))

    client = app.test_client()
    h = {'Authorization': f'Bearer {tok}'}

    # Sandbox submit & retrieve
    sb = client.post('/api/v1/sandbox/submit', data={'file': (io.BytesIO(b'%PDF-1.4'), 'doc.pdf')}, headers=h)
    assert sb.status_code == 202
    job_id = sb.get_json()['job_id']
    assert client.get(f'/api/v1/sandbox/jobs/{job_id}', headers=h).status_code == 200

    # Training campaign create & complete
    tc = client.post('/api/v1/training/campaigns', json={'title': 'Q1 Phishing Drill'}, headers=h)
    assert tc.status_code == 201
    cid = tc.get_json()['id']
    done = client.post(f'/api/v1/training/campaigns/{cid}/complete', json={'passed': True}, headers=h)
    assert done.status_code == 200
    assert done.get_json()['metrics']['pass_rate'] == 100.0
