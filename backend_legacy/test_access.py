from app import create_app

app = create_app('development')
with app.test_client() as client:
    print("="*60)
    print("ADMIN ACCESS TEST (test@aegis.com)")
    print("="*60)

    # Login as admin
    r = client.post('/api/auth/login', json={'email':'test@aegis.com','password':'Test12345!'})
    admin_token = r.get_json().get('access_token','')
    admin_headers = {'Authorization': f'Bearer {admin_token}'}
    
    # Test stats - admin should see ALL 13 scans
    r = client.get('/api/reports/stats', headers=admin_headers)
    stats = r.get_json()
    print(f"  Total scans visible:  {stats.get('total_scans')} (expected: 13)")
    print(f"  Threats blocked:      {stats.get('threats_blocked')} (expected: 5 phishing)")
    print(f"  Safe URLs:            {stats.get('safe_urls')} (expected: 5 safe)")

    r = client.get('/api/reports/history', headers=admin_headers)
    history = r.get_json()
    print(f"  History records:      {len(history)} (expected: 13)")

    print()
    print("="*60)
    print("REGULAR USER ACCESS TEST (user@techcorp.com)")
    print("="*60)
    
    # Login as regular user
    r = client.post('/api/auth/login', json={'email':'user@techcorp.com','password':'User12345!'})
    user_data = r.get_json()
    print(f"  Login status:  {r.status_code} | Role: {user_data.get('user',{}).get('role','?')}")
    user_token = user_data.get('access_token','')
    user_headers = {'Authorization': f'Bearer {user_token}'}

    # Regular user should see ONLY their 3 scans
    r = client.get('/api/reports/stats', headers=user_headers)
    stats = r.get_json()
    print(f"  Total scans visible:  {stats.get('total_scans')} (expected: 3 — only their own)")
    print(f"  Threats blocked:      {stats.get('threats_blocked')} (expected: 1)")
    print(f"  Safe URLs:            {stats.get('safe_urls')} (expected: 1)")

    r = client.get('/api/reports/history', headers=user_headers)
    history = r.get_json()
    print(f"  History records:      {len(history)} (expected: 3 — only their own)")

    print()
    print("="*60)
    print("CROSS-USER DATA ISOLATION TEST")
    print("="*60)
    # Confirm admin scans are NOT in regular user's history
    admin_targets = {'https://paypal-secure-login.tk/auth','https://apple-id-verify.net/confirm'}
    r = client.get('/api/reports/history', headers=user_headers)
    user_targets = {s['target'] for s in r.get_json()}
    leak = admin_targets & user_targets
    print(f"  Admin data leaked to regular user: {'YES (BUG!)' if leak else 'NO (Isolation working)'}")
    print(f"  User's own targets: {user_targets}")
    
    print()
    print("="*60)
    print("UNAUTHENTICATED ACCESS TEST")
    print("="*60)
    r = client.get('/api/reports/stats')
    print(f"  /api/reports/stats (no token): {r.status_code} (expected: 401)")
    r = client.get('/api/reports/history')
    print(f"  /api/reports/history (no token): {r.status_code} (expected: 401)")
    r = client.get('/api/incidents')
    print(f"  /api/incidents (no token): {r.status_code} (expected: 401)")
