from app import create_app, db
from werkzeug.security import generate_password_hash
from sqlalchemy import text

app = create_app('development')
with app.app_context():
    try:
        # 1. Ensure an organization exists
        org_check = db.session.execute(text("SELECT id FROM organizations WHERE name='Aegis Corp'")).fetchone()
        if not org_check:
            db.session.execute(text("INSERT INTO organizations (name, billing_email, created_at) VALUES ('Aegis Corp', 'billing@aegis.com', CURRENT_TIMESTAMP)"))
            org_id = db.session.execute(text("SELECT id FROM organizations WHERE name='Aegis Corp'")).fetchone()[0]
        else:
            org_id = org_check[0]

        pwd = generate_password_hash('Test12345!')

        # 2. Check if user exists
        user_check = db.session.execute(text("SELECT id FROM users WHERE email='test@aegis.com'")).fetchone()
        
        if user_check:
            db.session.execute(text(f"UPDATE users SET password_hash='{pwd}' WHERE email='test@aegis.com'"))
            print("Reset password for existing test@aegis.com account to Test12345!")
        else:
            db.session.execute(text(f"INSERT INTO users (username, email, password_hash, role, is_active, organization_id, created_at) VALUES ('admin', 'test@aegis.com', '{pwd}', 'admin', true, {org_id}, CURRENT_TIMESTAMP)"))
            print("Created new test@aegis.com admin account!")
            
        db.session.commit()
    except Exception as e:
        print(f"Database error: {e}")
        db.session.rollback()
