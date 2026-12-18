from app import create_app, db
from sqlalchemy import text

app = create_app('development')
with app.test_client() as client:
    # 1. Login
    r = client.post('/api/auth/login', json={'email':'test@aegis.com','password':'Test12345!'})
    data = r.get_json()
    print(f"LOGIN: {r.status_code} | Keys: {list(data.keys()) if data else 'None'}")
    token = data.get('access_token','') if data else ''

    headers = {'Authorization': f'Bearer {token}'}

    # 2. Test all dashboard endpoints
    endpoints = [
        '/api/reports/stats',
        '/api/reports/history',
        '/api/reports/distribution',
        '/api/reports/timeline',
        '/api/reports/health',
        '/api/incidents',
        '/api/v1/notifications/',
        '/api/ml/registry',
        '/api/reports/blocklist',
    ]
    
    for ep in endpoints:
        try:
            r = client.get(ep, headers=headers)
            body = r.get_json()
            print(f"  {r.status_code} | {ep} | {str(body)[:80]}")
        except Exception as e:
            print(f"  ERROR | {ep} | {e}")
