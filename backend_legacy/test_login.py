from app import create_app
from app.api.auth import login
from flask import request

app = create_app('development')
with app.test_request_context('/api/auth/login', json={'email': 'test@aegis.com', 'password': 'Test12345!'}):
    try:
        response, status = login()
        print(f"Status: {status}")
        print(f"Response: {response.get_json()}")
    except Exception as e:
        import traceback
        traceback.print_exc()
