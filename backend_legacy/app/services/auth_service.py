from app.models.user import User
from app.models.saas import Organization
from app import db, bcrypt
from flask_jwt_extended import create_access_token
from datetime import datetime, UTC

class AuthService:
    @staticmethod
    def register_user(username, email, password):
        # Validate email format
        import re
        email_regex = re.compile(r'[^@]+@[^@]+\.[^@]+')
        if not email_regex.match(email):
            return {"error": "Invalid email format"}, 400

        # Validate password strength
        if len(password) < 8:
            return {"error": "Password must be at least 8 characters long"}, 400

        # Check if user exists
        if User.query.filter_by(email=email).first():
            return {"error": "Email already registered"}, 400
        if User.query.filter_by(username=username).first():
            return {"error": "Username already taken"}, 400

        # Hash password
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        # Create new user and their organization
        new_org = Organization(
            name=f"{username}'s Organization",
            billing_email=email
        )
        db.session.add(new_org)
        db.session.flush() # Get the new_org.id

        # Force test@aegis to be permanent admin
        user_role = 'org_admin' if email == 'test@aegis.com' else 'employee'
        
        new_user = User(
            username=username,
            email=email,
            password_hash=hashed_password,
            organization_id=new_org.id,
            role=user_role
        )

        db.session.add(new_user)
        db.session.commit()

        return {"message": "User registered successfully", "user_id": new_user.id}, 201

    @staticmethod
    def login_user(email, password):
        user = User.query.filter_by(email=email).first()
        
        if not user or not bcrypt.check_password_hash(user.password_hash, password):
            return {"error": "Invalid email or password"}, 401

        if not user.is_active:
            return {"error": "Account is disabled"}, 403

        # Update last login
        user.last_login = datetime.now(UTC)
        db.session.commit()

        # Create JWT token
        access_token = create_access_token(identity=str(user.id))
        
        return {
            "message": "Login successful",
            "access_token": access_token,
            "user": user.to_dict()
        }, 200

    @staticmethod
    def get_user_by_id(user_id):
        user = db.session.get(User, user_id)
        if not user:
            return {"error": "User not found"}, 404
        return {"user": user.to_dict()}, 200

    @staticmethod
    def google_login_user(token):
        from google.oauth2 import id_token
        from google.auth.transport import requests
        import os
        # Must configure a real Google Client ID in production
        CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')
        if not CLIENT_ID or CLIENT_ID == 'YOUR_GOOGLE_CLIENT_ID_HERE':
            return {"error": "Google login is not configured on the server"}, 503
        
        try:
            # Verify the token with Google
            # If CLIENT_ID is just a placeholder, verification might fail if it's a real token.
            # But we must pass the CLIENT_ID to verify the audience.
            idinfo = id_token.verify_oauth2_token(token, requests.Request(), CLIENT_ID)
            
            email = idinfo['email']
            username = idinfo.get('name', email.split('@')[0])
            
            user = User.query.filter_by(email=email).first()
            
            if not user:
                # Create a new organization and user since they don't exist
                new_org = Organization(
                    name=f"{username}'s Organization",
                    billing_email=email
                )
                db.session.add(new_org)
                db.session.flush()

                import uuid
                user = User(
                    username=username + '_' + uuid.uuid4().hex[:8], # Ensure uniqueness
                    email=email,
                    password_hash=None,
                    auth_provider='google',
                    organization_id=new_org.id,
                    role='org_admin' if email == 'test@aegis.com' else 'employee'
                )
                db.session.add(user)
                db.session.commit()
            
            if not user.is_active:
                return {"error": "Account is disabled"}, 403
                
            # Update last login
            user.last_login = datetime.now(UTC)
            db.session.commit()

            # Create JWT token for our backend
            access_token = create_access_token(identity=str(user.id))
            
            return {
                "message": "Google Login successful",
                "access_token": access_token,
                "user": user.to_dict()
            }, 200
            
        except ValueError as e:
            # Invalid token
            return {"error": f"Invalid Google token: {str(e)}"}, 401
