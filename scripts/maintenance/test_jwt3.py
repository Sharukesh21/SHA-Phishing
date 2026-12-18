from app import create_app, db
from app.models.user import User
from flask_jwt_extended import create_access_token
import json

app = create_app()
with app.app_context():
    user = User.query.filter_by(email='test@aegis.com').first()
    if user:
        token = create_access_token(identity=str(user.id))
        print("Generated valid token for user.")
    else:
        print("User not found.")

with app.test_client() as client:
    response = client.get('/api/reports/stats', headers={'Authorization': f'Bearer {token}'})
    print("STATUS:", response.status_code)
    try:
        print("DATA:", response.json)
    except:
        print("TEXT:", response.text)
