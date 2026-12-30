import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('JWT_SECRET_KEY', 'test-jwt-secret-key')
os.environ.setdefault('ADMIN_EMAIL', 'admin@example.com')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')

from app import create_app, db
from app.models.user import User
from app.services.rbac import has_permission
from app.services.incident_workflow import can_transition_incident
from flask_jwt_extended import create_access_token


def test_remediation_e2e_flows():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        u1 = User(username='org1', email='org1@example.com', password_hash='x', organization_id=101)
        u2 = User(username='org2', email='org2@example.com', password_hash='x', organization_id=202)
        db.session.add_all([u1, u2])
        db.session.commit()
        tok1 = create_access_token(identity=str(u1.id))
        tok2 = create_access_token(identity=str(u2.id))

    client = app.test_client()
    h1 = {'Authorization': f'Bearer {tok1}'}
    h2 = {'Authorization': f'Bearer {tok2}'}

    # 1. Cross-tenant ThreatRelationship isolation
    r_a = client.post('/api/v1/threat-graph/indicators', json={'indicator_type': 'domain', 'value': 'a.com'}, headers=h1)
    r_b = client.post('/api/v1/threat-graph/indicators', json={'indicator_type': 'domain', 'value': 'b.com'}, headers=h2)
    id_a = r_a.get_json()['data']['id']
    id_b = r_b.get_json()['data']['id']

    cross = client.post('/api/v1/threat-graph/relationships', json={'source_id': id_a, 'target_id': id_b, 'relation_type': 'resolves_to'}, headers=h1)
    assert cross.status_code == 404

    # 2. Email > 2 MB returns HTTP 413
    oversized = b'x' * (2 * 1024 * 1024 + 10)
    resp_413 = client.post('/api/scan/email/forensics', json={'raw_email': oversized.decode('latin1')}, headers=h1)
    assert resp_413.status_code == 413

    # 3. Email with suspicious URL & unverified header
    raw_eml = (
        'From: a@example.com\r\nAuthentication-Results: spf=pass\r\n\r\n'
        'Visit http://192.168.1.5/login'
    )
    resp_eml = client.post('/api/scan/email/forensics', json={'raw_email': raw_eml}, headers=h1)
    assert resp_eml.status_code == 200
    body = resp_eml.get_json()
    assert body['spf'] == 'unverified'
    assert any('IP-based URL host' in f['indicators'] for f in body['url_findings'])

    # 4. Browser settings & report persistence
    put_s = client.put('/api/browser/settings', json={'enabled': False, 'block_malicious': True}, headers=h1)
    assert put_s.status_code == 200
    get_s = client.get('/api/browser/settings', headers=h1)
    assert get_s.get_json()['enabled'] is False

    rep = client.post('/api/browser/report', json={'url': 'https://evil.example.com'}, headers=h1)
    assert rep.status_code == 201


def test_unified_rbac_and_incident_states():
    assert has_permission('org_owner', 'org:manage') is True
    assert has_permission('analyst', 'org:manage') is False
    assert can_transition_incident('NEW', 'ACKNOWLEDGED') is True
    assert can_transition_incident('NEW', 'RESOLVED') is False
