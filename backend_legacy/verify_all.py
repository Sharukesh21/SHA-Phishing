from app import create_app
app = create_app('development')

with app.test_client() as client:
    # Full login flow
    r = client.post('/api/auth/login', json={'email':'test@aegis.com','password':'Test12345!'})
    data = r.get_json()
    token = data.get('access_token','')
    headers = {'Authorization': f'Bearer {token}'}
    print(f"LOGIN: {r.status_code}")

    # Test every endpoint the dashboard uses
    endpoints = [
        ('GET', '/api/reports/stats'),
        ('GET', '/api/reports/history'),
        ('GET', '/api/reports/distribution'),
        ('GET', '/api/reports/timeline'),
        ('GET', '/api/incidents'),
        ('GET', '/api/v1/notifications/'),
        ('GET', '/api/reports/blocklist'),
        ('GET', '/api/ml/registry'),
        ('GET', '/api/ml/feature-importance'),
        ('GET', '/api/ml/drift'),
        ('GET', '/api/reports/ops-metrics'),
        ('GET', '/api/reports/health'),
    ]
    
    all_pass = True
    for method, ep in endpoints:
        r = client.get(ep, headers=headers)
        status = 'PASS' if r.status_code == 200 else 'FAIL'
        if status == 'FAIL':
            all_pass = False
        print(f"  {status} {r.status_code} {ep}")
    
    print()
    if all_pass:
        print('ALL ENDPOINTS PASSING. Dashboard will load data correctly.')
    else:
        print('SOME ENDPOINTS FAILING. Check above.')
