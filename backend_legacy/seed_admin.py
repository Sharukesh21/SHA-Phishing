from app import create_app, db
from app.models.user import User, Organization
from werkzeug.security import generate_password_hash
import logging

app = create_app('development')
with app.app_context():
    try:
        # Create a default organization if none exists
        org = Organization.query.filter_by(name='Aegis Corp').first()
        if not org:
            org = Organization(name='Aegis Corp')
            db.session.add(org)
            db.session.commit()
            print("Created default organization.")
            
        # Create or update the admin user
        user = User.query.filter_by(email='test@aegis.com').first()
        if not user:
            user = User(
                username='admin',
                email='test@aegis.com',
                password_hash=generate_password_hash('Test12345!'),
                role='admin',
                organization_id=org.id
            )
            db.session.add(user)
            db.session.commit()
            print("Successfully created test@aegis.com admin user!")
        else:
            user.password_hash = generate_password_hash('Test12345!')
            db.session.commit()
            print("Successfully reset test@aegis.com password to Test12345!")
            
    except Exception as e:
        print(f"Error seeding database: {e}")
