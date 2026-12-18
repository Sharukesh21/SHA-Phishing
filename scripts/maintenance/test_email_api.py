from app import create_app
from app.models.user import User
from flask_jwt_extended import create_access_token

app = create_app()
with app.test_client() as client:
    with app.app_context():
        user = User.query.filter_by(email="test@aegis.com").first()
        token = create_access_token(identity=str(user.id))
        
        with open("test_emails/01_safe_email.eml", "r", encoding="utf-8") as f:
            safe_content = f.read()
        resp_safe = client.post("/api/scan/email", json={"content": safe_content}, headers={"Authorization": f"Bearer {token}"})
        print("Safe Email Scan:", resp_safe.status_code, resp_safe.get_json()["result"]["status"], "Score:", resp_safe.get_json()["result"]["risk_score"])
        
        with open("test_emails/02_phishing_email.eml", "r", encoding="utf-8") as f:
            phish_content = f.read()
        resp_phish = client.post("/api/scan/email", json={"content": phish_content}, headers={"Authorization": f"Bearer {token}"})
        print("Phishing Email Scan:", resp_phish.status_code, resp_phish.get_json()["result"]["status"], "Score:", resp_phish.get_json()["result"]["risk_score"])
