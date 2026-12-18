from app import create_app, db, bcrypt
from sqlalchemy import text

app = create_app('development')
with app.app_context():
    try:
        # Use flask_bcrypt (same as the app uses to verify)
        pwd = bcrypt.generate_password_hash('Test12345!').decode('utf-8')

        # Ensure org exists
        org_check = db.session.execute(text("SELECT id FROM organizations WHERE name='Aegis Corp'")).fetchone()
        if not org_check:
            db.session.execute(text("INSERT INTO organizations (name, billing_email, created_at) VALUES ('Aegis Corp', 'billing@aegis.com', CURRENT_TIMESTAMP)"))
            db.session.flush()
            org_id = db.session.execute(text("SELECT id FROM organizations WHERE name='Aegis Corp'")).fetchone()[0]
        else:
            org_id = org_check[0]

        # Delete old broken user if exists, re-create with correct hash
        db.session.execute(text("DELETE FROM users WHERE email='test@aegis.com'"))
        db.session.execute(text(
            f"INSERT INTO users (username, email, password_hash, role, is_active, organization_id, created_at) "
            f"VALUES ('admin', 'test@aegis.com', '{pwd}', 'admin', 1, {org_id}, CURRENT_TIMESTAMP)"
        ))
        db.session.commit()
        print("SUCCESS! test@aegis.com created with bcrypt-compatible password: Test12345!")
    except Exception as e:
        import traceback
        traceback.print_exc()
        db.session.rollback()
