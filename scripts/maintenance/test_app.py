from app import create_app
import os
app = create_app()
with app.app_context():
    from app.models.user import User
    u = User.query.filter_by(email='test@aegis.com').first()
    print("ADMIN_EMAIL is:", os.environ.get('ADMIN_EMAIL'))
    print("User email is:", u.email)
    print("to_dict returns:", u.to_dict())
