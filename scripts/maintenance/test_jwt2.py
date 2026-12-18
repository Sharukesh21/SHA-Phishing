from app import create_app
from flask_jwt_extended import create_access_token
import requests
import json

app = create_app()
with app.app_context():
    # Create a fresh token using the CURRENT secret key loaded by the app
    token = create_access_token(identity=1)

with app.test_client() as client:
    response = client.get('/api/reports/stats', headers={'Authorization': f'Bearer {token}'})
    print("STATUS:", response.status_code)
    try:
        print("DATA:", response.json)
    except:
        print("TEXT:", response.text)
