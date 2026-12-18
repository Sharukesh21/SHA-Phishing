from app import create_app
from flask_jwt_extended import create_access_token
import requests

app = create_app()
with app.app_context():
    # old token generated with a different secret
    app.config['JWT_SECRET_KEY'] = 'old_secret_key_12345'
    token = create_access_token(identity=1)

app2 = create_app()
with app2.test_client() as client:
    response = client.get('/api/reports/stats', headers={'Authorization': f'Bearer {token}'})
    print("STATUS:", response.status_code)
    print("DATA:", response.json)
