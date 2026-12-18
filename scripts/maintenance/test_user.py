from app import create_app, db
from app.models.user import User

app = create_app()
with app.app_context():
    user = User.query.filter_by(email='test@aegis.com').first()
    if user:
        print(user.to_dict())
