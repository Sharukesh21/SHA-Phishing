from app import create_app, db
from sqlalchemy import text

app = create_app('development')
with app.test_client() as c:
    # Login as admin
    r = c.post('/api/auth/login', json={'email':'test@aegis.com','password':'Test12345!'})
    token = r.get_json().get('access_token','')
    h = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}

    print('--- TEST 1: List simulations ---')
    r = c.get('/api/v1/enterprise/simulations', headers=h)
    print(f'  GET /simulations: {r.status_code} -> {r.get_json()}')

    print('--- TEST 2: Launch campaign ---')
    import json
    payload = json.dumps({'name': 'Test Campaign', 'template': 'Password Reset Request', 'target_emails': ['alice@testcorp.com','bob@testcorp.com']})
    r = c.post('/api/v1/enterprise/simulations', data=payload, headers=h)
    print(f'  POST /simulations: {r.status_code} -> {str(r.get_json())[:300]}')

    print('--- TEST 3: List simulations after launch ---')
    r = c.get('/api/v1/enterprise/simulations', headers=h)
    d = r.get_json()
    print(f'  GET /simulations: {r.status_code} -> campaigns count: {len(d.get("data", []))}')
    if d.get('data'):
        c0 = d['data'][0]
        print(f'  Campaign: name={c0.get("name")} status={c0.get("status")} sent={c0.get("emails_sent")} targets={c0.get("total_targets")}')
