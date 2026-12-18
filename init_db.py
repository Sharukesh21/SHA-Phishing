from app import create_app, db
from app.models.user import User

app = create_app()
with app.app_context():
    db.create_all()
    # Check if admin user exists
    admin = User.query.filter_by(email='test@aegis.com').first()
    if not admin:
        admin = User(name='System Admin', email='test@aegis.com', role='super_admin')
        admin.set_password('Test12345!')
        db.session.add(admin)
        db.session.commit()
        print('Created admin user.')
    else:
        print('Admin user already exists.')
    print('Database initialized.')
