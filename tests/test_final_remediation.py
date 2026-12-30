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
from app.services.incident_workflow import can_transition_incident
from flask_jwt_extended import create_access_token


def test_final_remediation_sandbox_and_training_isolation():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        u1 = User(username='t1', email='t1@example.com', password_hash='x', organization_id=10)
        u2 = User(username='t2', email='t2@example.com', password_hash='x', organization_id=20)
        db.session.add_all([u1, u2])
        db.session.commit()
        tok1 = create_access_token(identity=str(u1.id))
        tok2 = create_access_token(identity=str(u2.id))

    client = app.test_client()
    h1 = {'Authorization': f'Bearer {tok1}'}
    h2 = {'Authorization': f'Bearer {tok2}'}

    # Sandbox returns honest 'inconclusive' (never fake 'safe') and deduplicates
    sb1 = client.post('/api/v1/sandbox/submit', data={'file': (io.BytesIO(b'%PDF-1.4'), 'doc.pdf')}, headers=h1)
    assert sb1.status_code == 202
    assert sb1.get_json()['verdict'] == 'inconclusive'
    sb_dup = client.post('/api/v1/sandbox/submit', data={'file': (io.BytesIO(b'%PDF-1.4'), 'doc.pdf')}, headers=h1)
    assert sb_dup.status_code == 200

    # Training cross-tenant isolation
    tc = client.post('/api/v1/training/campaigns', json={'title': 'Org 10 Drill'}, headers=h1)
    assert tc.status_code == 201
    cid = tc.get_json()['id']
    cross = client.post(f'/api/v1/training/campaigns/{cid}/complete', json={'passed': True}, headers=h2)
    assert cross.status_code == 404


def test_canonical_incident_reopen_and_transitions():
    assert can_transition_incident('NEW', 'ACKNOWLEDGED') is True
    assert can_transition_incident('RESOLVED', 'INVESTIGATING') is True
    assert can_transition_incident('NEW', 'RESOLVED') is False
